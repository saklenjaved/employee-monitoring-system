"""A22 attacks: the employee monitoring page states this person's own monitoring and account state.

Intent, taken from docs/todo.md A22, architecture §7.3 and the rules (not from the code):
- The page and its live panel state this person's own monitoring state, with the same states and
  words as the Admin People list. The organization's switch is never presented as the person's state.
- The organization's switch being off is still visible and named as the organization's.
- A person with an invitation that is not accepted yet reads "Pending activation". A deactivated
  person still reads "Deactivated".
- A Manager sees only members of their own teams. Another organization gets "not found" and no data.
- Looking at the page creates or changes nothing.
"""
import re
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import ActivationCode, Membership, MembershipStatus, Role, User
from accounts.services import open_invitation
from accounts.tests.factories import make_org, make_super_admin, make_user
from analytics.tests.helpers import make_device
from audit.models import AuditLog
from devices.models import Device, MonitoringStart
from devices.start import monitoring_status
from monitoring.models import MonitoringPolicy
from screenshots.models import ScreenshotPolicy
from workforce.lifecycle import remove_person
from workforce.models import Team, UserTeam

PAGE = "dashboard_employee"
LIVE = "dashboard_employee_live"

NOT_CONNECTED = "Not connected"
PENDING_APPROVAL = "Not started"
AWAITING = "Approved – Waiting for employee"
STARTING = "Starting monitoring"
REQUESTED = "Start requested"
ACTIVE = "Monitoring active"
PAUSED = "Monitoring paused"
LOST = "Device offline"
ERROR = "Error"
START_TIMED_OUT = "Start timed out"
MONITORING_WORDS = {NOT_CONNECTED, PENDING_APPROVAL, AWAITING, STARTING, REQUESTED, ACTIVE, PAUSED, LOST, ERROR, START_TIMED_OUT}
ORG_OFF = "Monitoring off for the organization"


def words(html):
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


def header_pills(html):
    """The text of each pill under the person's name."""
    block = html.split('<div class="pills">')[1].split('<div class="actions">')[0]
    return [words(text) for text in re.findall(r"<span[^>]*>(.*?)</span>", block, re.S)]


def fact(html, term):
    """The words beside a <dt> term."""
    found = re.findall(rf"<dt>{term}</dt>\s*<dd[^>]*>(.*?)</dd>", html, re.S)
    assert len(found) == 1, f"expected one '{term}' fact, found {len(found)}"
    return words(found[0])


class StateBase(TestCase):
    def setUp(self):
        self.org = make_org("Org A")
        self.other_org = make_org("Org B")
        self.admin = make_user("admin@a.test", Role.ADMIN, self.org, "Ada Admin")
        self.other_admin = make_user("admin@b.test", Role.ADMIN, self.other_org, "Bea Admin")
        self.employee = make_user("erin@a.test", Role.EMPLOYEE, self.org, "Erin One")

    # --- building PCs ---

    def pc(self, seen_minutes_ago=0, person=None, name="PC", **fields):
        """A PC of the person. seen_minutes_ago=None means it has never checked in."""
        device = make_device(person or self.employee, name)
        if seen_minutes_ago is not None:
            fields["last_seen_at"] = timezone.now() - timedelta(minutes=seen_minutes_ago)
        Device.objects.filter(pk=device.pk).update(**fields)
        return device

    def start(self, device, status, expires_in_hours=1, authorized_in_hours=None):
        now = timezone.now()
        return MonitoringStart.objects.create(
            organization=device.organization,
            user=device.user,
            device=device,
            status=status,
            expires_at=now + timedelta(hours=expires_in_hours),
            authorized_until=None if authorized_in_hours is None else now + timedelta(hours=authorized_in_hours),
        )

    def collecting_pc(self, **fields):
        fields.setdefault("monitoring_state", "active")
        device = self.pc(**fields)
        self.start(device, MonitoringStart.Status.CONFIRMED, authorized_in_hours=4)
        return device

    # --- reading pages ---

    def html(self, name=PAGE, person=None, viewer=None):
        self.client.force_login(viewer or self.admin)
        response = self.client.get(reverse(name, args=[(person or self.employee).pk]))
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def people_cell(self, column, person=None):
        """One cell of this person's row on the Admin People list."""
        person = person or self.employee
        self.client.force_login(self.admin)
        page = self.client.get(reverse("person_list")).content.decode()
        for row in re.findall(r"<tr>(.*?)</tr>", page, re.S):
            if f">{person.email}</td>" in row:
                cell = re.search(rf'<td data-label="{column}"[^>]*>(.*?)</td>', row, re.S).group(1)
                # Links in the cell (View monitoring, and the setup link of a person with no PC) are not the state.
                return words(re.sub(r"<a .*?</a>", "", cell, flags=re.S)).strip()
        self.fail(f"{person.email} is not on the People list")

    def assert_state(self, expected, viewer=None):
        """The full page, its header, its live card, the live panel and People all say `expected`."""
        page = self.html(viewer=viewer)
        panel = self.html(LIVE, viewer=viewer)
        self.assertEqual(fact(page, "Monitoring"), expected, "full page, live card")
        self.assertEqual(fact(panel, "Monitoring"), expected, "live panel")
        shown = [pill for pill in header_pills(page) if pill in MONITORING_WORDS]
        if expected == NOT_CONNECTED:
            self.assertIn(shown, ([], [NOT_CONNECTED]), "header claims a state for someone with no PC")
            self.assertIn("No PC connected", header_pills(page))
        else:
            self.assertEqual(shown, [expected], "header")
        for body in (page, panel):
            self.assertNotIn("Monitoring on", body)
        self.assertEqual(self.people_cell("Monitoring"), expected, "People list")


class EveryMonitoringStatusTests(StateBase):
    def test_no_pc_reads_not_connected(self):
        self.assert_state(NOT_CONNECTED)

    def test_installed_pc_without_a_start_reads_not_started(self):
        self.pc()
        self.assert_state(PENDING_APPROVAL)

    def test_admin_approval_reads_waiting_for_employee(self):
        self.start(self.pc(), MonitoringStart.Status.AWAITING_CONSENT)
        self.assert_state(AWAITING)

    def test_waiting_start_on_an_online_pc_reads_starting(self):
        self.start(self.pc(), MonitoringStart.Status.PENDING)
        self.assert_state(STARTING)

    def test_waiting_start_on_a_silent_pc_reads_start_requested(self):
        self.start(self.pc(seen_minutes_ago=60), MonitoringStart.Status.PENDING)
        self.assert_state(REQUESTED)

    def test_confirmed_and_collecting_reads_active(self):
        self.collecting_pc()
        self.assert_state(ACTIVE)

    def test_confirmed_outside_hours_reads_paused(self):
        self.collecting_pc(monitoring_state="paused_hours")
        self.assert_state(PAUSED)

    def test_confirmed_in_a_remote_session_reads_paused(self):
        self.collecting_pc(monitoring_state="unsupported_session")
        self.assert_state(PAUSED)

    def test_collecting_pc_that_went_silent_reads_connection_lost(self):
        self.collecting_pc(seen_minutes_ago=60)
        self.assert_state(LOST)

    def test_start_that_ran_out_unconfirmed_reads_start_timed_out(self):
        self.start(self.pc(), MonitoringStart.Status.PENDING, expires_in_hours=-1)
        self.assert_state(START_TIMED_OUT)

    def test_authorization_that_ran_out_never_reads_active(self):
        device = self.pc(monitoring_state="active")
        self.start(device, MonitoringStart.Status.CONFIRMED, authorized_in_hours=-1)
        self.assert_state(PENDING_APPROVAL)

    def test_approval_that_ran_out_no_longer_reads_waiting_for_employee(self):
        self.start(self.pc(), MonitoringStart.Status.AWAITING_CONSENT, expires_in_hours=-1)
        self.assert_state(PENDING_APPROVAL)

    def test_manager_reads_the_same_state_as_the_admin(self):
        manager = make_user("boss@a.test", Role.MANAGER, self.org, "Mia Manager")
        team = Team.objects.create(organization=self.org, name="Support")
        for person in (manager, self.employee):
            UserTeam.objects.create(organization=self.org, team=team, user=person)
        self.collecting_pc()
        self.assert_state(ACTIVE, viewer=manager)

    def test_live_panel_follows_a_change_of_state(self):
        device = self.collecting_pc()
        self.assertEqual(fact(self.html(LIVE), "Monitoring"), ACTIVE)
        Device.objects.filter(pk=device.pk).update(is_active=False)
        self.assertEqual(fact(self.html(LIVE), "Monitoring"), NOT_CONNECTED)

    def test_coworkers_collecting_pc_does_not_make_this_person_monitored(self):
        coworker = make_user("carl@a.test", Role.EMPLOYEE, self.org, "Carl Coworker")
        self.collecting_pc(person=coworker, focus_app="carl-secret.exe")
        self.assert_state(NOT_CONNECTED)
        self.assertNotIn("carl-secret.exe", self.html() + self.html(LIVE))


class SeveralAndRevokedPcTests(StateBase):
    def test_revoked_collecting_pc_reads_not_connected(self):
        self.collecting_pc(is_active=False, focus_app="old.exe")
        self.assert_state(NOT_CONNECTED)
        self.assertNotIn("PC online", self.html() + self.html(LIVE))
        self.assertNotIn("old.exe", self.html() + self.html(LIVE))

    def test_revoked_pc_seen_later_does_not_hide_the_working_one(self):
        self.pc(seen_minutes_ago=30, name="Working")
        self.collecting_pc(name="Revoked", is_active=False)
        self.assert_state(LOST)

    def test_a_collecting_pc_is_not_hidden_by_one_seen_later(self):
        # Monitoring is on, so the page must say so, whichever PC checked in last.
        self.collecting_pc(seen_minutes_ago=5, name="Old")
        self.pc(seen_minutes_ago=0, name="New")
        self.assert_state(ACTIVE)

    def test_a_never_seen_second_pc_does_not_hide_the_collecting_one(self):
        self.collecting_pc(name="Real")
        self.pc(seen_minutes_ago=None, name="Never seen")
        self.assert_state(ACTIVE)
        self.assertIn("PC online", header_pills(self.html()))

    def test_two_never_seen_pcs_read_the_same_as_the_employees_own_state(self):
        """The Admin's approval goes to the newest PC. The page must not read the older one."""
        older = self.pc(seen_minutes_ago=None, name="Older")
        newer = self.pc(seen_minutes_ago=None, name="Newer")
        Device.objects.filter(pk=older.pk).update(registered_at=timezone.now() - timedelta(days=3))
        self.start(newer, MonitoringStart.Status.AWAITING_CONSENT)
        self.assertEqual(monitoring_status(self.employee), "awaiting_consent")
        self.assertEqual(fact(self.html(LIVE), "Monitoring"), AWAITING)


class PcFiledUnderAnotherOrganizationTests(StateBase):
    def setUp(self):
        super().setUp()
        device = self.collecting_pc(focus_app="orgb-secret.exe", focus_title="Org B payroll")
        Device.objects.filter(pk=device.pk).update(organization=self.other_org)
        MonitoringStart.objects.filter(device=device).update(organization=self.other_org)

    def test_it_does_not_count_as_this_persons_monitoring(self):
        for body in (self.html(), self.html(LIVE)):
            self.assertEqual(fact(body, "Monitoring"), NOT_CONNECTED)
        self.assertEqual(self.people_cell("Monitoring"), NOT_CONNECTED)

    def test_its_focused_window_is_never_shown(self):
        for name in (PAGE, LIVE):
            body = self.html(name)
            self.assertNotIn("orgb-secret.exe", body)
            self.assertNotIn("Org B payroll", body)

    def test_the_page_does_not_call_that_pc_online(self):
        self.assertIn("No PC connected", header_pills(self.html()))
        self.assertNotIn("PC online", self.html(LIVE))


class OrganizationSwitchTests(StateBase):
    def switch(self, organization, enabled):
        MonitoringPolicy.objects.update_or_create(organization=organization, defaults={"enabled": enabled})

    def test_switch_off_is_named_as_the_organizations_for_a_person_with_no_pc(self):
        self.switch(self.org, False)
        page = self.html()
        self.assertIn(ORG_OFF, header_pills(page))
        self.assertEqual(fact(page, "Organization setting"), "Off")
        self.assertEqual(fact(page, "Monitoring"), NOT_CONNECTED)

    def test_switch_off_is_still_visible_beside_the_persons_own_state(self):
        self.switch(self.org, False)
        self.pc()
        pills = header_pills(self.html())
        self.assertIn(ORG_OFF, pills)
        self.assertIn(PENDING_APPROVAL, pills)

    def test_switch_on_is_never_presented_as_the_persons_state(self):
        self.switch(self.org, True)
        page = self.html()
        self.assertNotIn(ORG_OFF, page)
        self.assertNotIn("Monitoring on", page)
        self.assertNotIn(ACTIVE, page)
        self.assertEqual(fact(page, "Organization setting"), "On")
        self.assertEqual(fact(page, "Monitoring"), NOT_CONNECTED)
        self.assertEqual(fact(self.html(LIVE), "Monitoring"), NOT_CONNECTED)

    def test_another_organizations_switch_off_is_not_shown_here(self):
        self.switch(self.org, True)
        self.switch(self.other_org, False)
        self.assertNotIn(ORG_OFF, self.html())

    def test_manager_sees_the_switch_off_named_as_the_organizations(self):
        manager = make_user("boss@a.test", Role.MANAGER, self.org, "Mia Manager")
        team = Team.objects.create(organization=self.org, name="Support")
        for person in (manager, self.employee):
            UserTeam.objects.create(organization=self.org, team=team, user=person)
        self.switch(self.org, False)
        self.assertIn(ORG_OFF, header_pills(self.html(viewer=manager)))


class AccountStateTests(StateBase):
    def invite(self, email="wait@a.test"):
        person, _, _ = open_invitation(self.admin, self.org, email, "Wait Person", Role.EMPLOYEE)
        return person

    def assert_account(self, expected, person=None):
        """The header pill, the Account fact and the People list all say `expected`, and nothing else."""
        page = self.html(person=person)
        states = {"Active", "Deactivated", "Pending activation"}
        self.assertEqual([p for p in header_pills(page) if p in states], [expected], "header")
        self.assertEqual(fact(page, "Account"), expected, "profile card")
        self.assertEqual(self.people_cell("Status", person), expected, "People list")

    def test_invited_person_reads_pending_activation(self):
        self.assert_account("Pending activation", self.invite())

    def test_expired_invitation_still_reads_pending_activation(self):
        person = self.invite()
        ActivationCode.objects.filter(membership__user=person).update(expires_at=timezone.now() - timedelta(days=2))
        self.assert_account("Pending activation", person)

    def test_invitation_removed_before_it_was_accepted_reads_deactivated(self):
        person = self.invite()
        remove_person(self.admin, person)
        self.assert_account("Deactivated", person)

    def test_removed_person_invited_again_reads_pending_activation(self):
        remove_person(self.admin, self.employee)
        self.assert_account("Deactivated")
        open_invitation(self.admin, self.org, self.employee.email, "Erin One", Role.EMPLOYEE)
        self.assert_account("Pending activation")

    def test_deactivated_person_with_an_active_membership_reads_deactivated(self):
        User.objects.filter(pk=self.employee.pk).update(is_active=False)
        self.assert_account("Deactivated")

    def test_active_person_reads_active(self):
        self.assert_account("Active")

    def test_invitation_waiting_in_another_organization_does_not_show_here(self):
        remove_person(self.admin, self.employee)
        Membership.objects.create(
            user=self.employee, organization=self.other_org, role=Role.EMPLOYEE, status=MembershipStatus.PENDING
        )
        self.assert_account("Deactivated")

    def test_a_membership_waiting_for_a_role_is_not_called_an_invitation(self):
        remove_person(self.admin, self.employee)
        Membership.objects.create(
            user=self.employee, organization=self.org, role="", status=MembershipStatus.PENDING
        )
        self.assert_account("Deactivated")


class WhoMayLookTests(StateBase):
    def setUp(self):
        super().setUp()
        self.manager = make_user("boss@a.test", Role.MANAGER, self.org, "Mia Manager")
        self.team = Team.objects.create(organization=self.org, name="Support")
        self.other_team = Team.objects.create(organization=self.org, name="Sales")
        UserTeam.objects.create(organization=self.org, team=self.team, user=self.manager)
        self.link = UserTeam.objects.create(organization=self.org, team=self.team, user=self.employee)
        self.collecting_pc(focus_app="erin-only.exe")

    def assert_refused(self, viewer, status=404, person=None):
        self.client.force_login(viewer)
        for name in (PAGE, LIVE):
            response = self.client.get(reverse(name, args=[(person or self.employee).pk]))
            self.assertEqual(response.status_code, status, name)
            body = response.content.decode()
            for secret in ("Erin One", "erin@a.test", "erin-only.exe", ACTIVE):
                self.assertNotIn(secret, body, name)

    def test_another_organizations_admin_gets_not_found_and_no_data(self):
        self.assert_refused(self.other_admin)

    def test_another_organizations_manager_gets_not_found_and_no_data(self):
        stranger = make_user("boss@b.test", Role.MANAGER, self.other_org, "Bo Manager")
        UserTeam.objects.create(organization=self.other_org, team=self.team, user=stranger)
        self.assert_refused(stranger)

    def test_manager_of_another_team_gets_not_found(self):
        stranger = make_user("sales@a.test", Role.MANAGER, self.org, "Sal Manager")
        UserTeam.objects.create(organization=self.org, team=self.other_team, user=stranger)
        self.assert_refused(stranger)

    def test_manager_loses_the_page_when_the_person_is_transferred_to_another_team(self):
        self.link.delete()
        UserTeam.objects.create(organization=self.org, team=self.other_team, user=self.employee)
        self.assert_refused(self.manager)

    def test_manager_loses_the_page_when_their_own_team_link_ends(self):
        UserTeam.objects.filter(user=self.manager).delete()
        self.assert_refused(self.manager)

    def test_managers_team_link_filed_under_another_organization_gives_no_access(self):
        UserTeam.objects.filter(user=self.manager).update(organization=self.other_org)
        self.assert_refused(self.manager)

    def test_person_who_moved_to_another_organization_is_not_found_for_the_old_one(self):
        User.objects.filter(pk=self.employee.pk).update(organization=self.other_org)
        self.assert_refused(self.admin)
        self.assert_refused(self.manager)

    def test_new_organization_does_not_read_the_old_organizations_pc(self):
        User.objects.filter(pk=self.employee.pk).update(organization=self.other_org)
        for name in (PAGE, LIVE):
            body = self.html(name, viewer=self.other_admin)
            self.assertEqual(fact(body, "Monitoring"), NOT_CONNECTED)
            self.assertNotIn("erin-only.exe", body)

    def test_employee_cannot_open_a_coworkers_page(self):
        coworker = make_user("carl@a.test", Role.EMPLOYEE, self.org, "Carl Coworker")
        self.assert_refused(coworker, status=403)

    def test_super_admin_is_forbidden(self):
        self.assert_refused(make_super_admin(), status=403)

    def test_anonymous_visitor_is_sent_to_sign_in_with_no_data(self):
        for name in (PAGE, LIVE):
            response = self.client.get(reverse(name, args=[self.employee.pk]))
            self.assertEqual(response.status_code, 302)
            self.assertEqual(response.content, b"")

    def test_an_admins_id_is_not_an_employee_page(self):
        self.client.force_login(self.admin)
        for name in (PAGE, LIVE):
            self.assertEqual(self.client.get(reverse(name, args=[self.admin.pk])).status_code, 404)

    def test_organization_id_in_the_query_changes_nothing(self):
        self.client.force_login(self.other_admin)
        response = self.client.get(
            reverse(PAGE, args=[self.employee.pk]), {"organization_id": self.org.pk, "organization": self.org.pk}
        )
        self.assertEqual(response.status_code, 404)


class LookingChangesNothingTests(StateBase):
    def view_both(self):
        self.html(PAGE)
        self.html(LIVE)

    def test_opening_the_full_page_creates_no_monitoring_policy(self):
        self.html(PAGE)
        self.assertEqual(MonitoringPolicy.objects.count(), 0)

    def test_the_live_panel_creates_no_monitoring_policy(self):
        self.html(LIVE)
        self.assertEqual(MonitoringPolicy.objects.count(), 0)

    def test_viewing_creates_no_screenshot_policy(self):
        self.view_both()
        self.assertEqual(ScreenshotPolicy.objects.count(), 0)

    def test_viewing_does_not_change_an_existing_policy(self):
        MonitoringPolicy.objects.create(organization=self.org, enabled=False)
        before = list(MonitoringPolicy.objects.values())
        self.view_both()
        self.assertEqual(list(MonitoringPolicy.objects.values()), before)

    def test_viewing_changes_no_start_and_no_pc_and_writes_no_audit_entry(self):
        self.start(self.pc(), MonitoringStart.Status.PENDING, expires_in_hours=-1)
        starts, pcs = list(MonitoringStart.objects.values()), list(Device.objects.values())
        audits = AuditLog.objects.count()
        self.view_both()
        self.assertEqual(list(MonitoringStart.objects.values()), starts)
        self.assertEqual(list(Device.objects.values()), pcs)
        self.assertEqual(AuditLog.objects.count(), audits)
