"""Attacks on A22 (the monitoring pill shows the employee's own state) and A23 ("Needs attention" counts)."""
import re
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import EndReason, MembershipStatus, Role
from accounts.services import open_invitation
from accounts.tests.factories import make_org, make_user
from devices.models import Device, MonitoringStart
from devices.tests.test_setup import make_device
from workforce.models import Team, UserTeam

PILL = re.compile(r'<span class="pill[^"]*">\s*([^<]*?)\s*</span>')
LIVE_MONITORING = re.compile(r"<dt>Monitoring</dt>\s*<dd>\s*<span[^>]*>\s*([^<]*?)\s*</span>")


class MonitoringPillTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a, cls.org_b = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org_a)
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.org_b)
        cls.manager = make_user("m@a.test", Role.MANAGER, cls.org_a)
        cls.emp = make_user("e@a.test", Role.EMPLOYEE, cls.org_a, "Employee A")
        cls.other = make_user("o@a.test", Role.EMPLOYEE, cls.org_a, "Other Person")
        team = Team.objects.create(organization=cls.org_a, name="Team")
        for user in (cls.manager, cls.emp):
            UserTeam.objects.create(organization=cls.org_a, team=team, user=user)

    def pc(self, user=None, state="", seen=True):
        device = make_device(user or self.emp, last_seen=timezone.now() if seen else None)
        Device.objects.filter(pk=device.pk).update(monitoring_state=state)
        return device

    def start(self, device, status, authorized_for=None):
        now = timezone.now()
        return MonitoringStart.objects.create(
            organization=device.organization,
            user=device.user,
            device=device,
            status=status,
            expires_at=now + timedelta(minutes=5),
            authorized_until=None if authorized_for is None else now + authorized_for,
        )

    def labels(self, viewer=None):
        """The monitoring words on the full page's pill and on the refreshed live card."""
        self.client.force_login(viewer or self.admin)
        page = self.client.get(reverse("dashboard_employee", args=[self.emp.pk])).content.decode()
        card = self.client.get(reverse("dashboard_employee_live", args=[self.emp.pk])).content.decode()
        pills = [p for p in PILL.findall(page) if "onitoring" in p or "employee" in p.lower()]
        return pills, LIVE_MONITORING.findall(card)

    def assert_says(self, label, viewer=None):
        self.assertEqual(self.labels(viewer), ([label], [label]))

    def test_never_installed_is_not_set_up_even_though_the_organization_policy_is_on(self):
        self.assert_says("Monitoring not set up")

    def test_a_revoked_pc_is_not_set_up_even_with_an_old_running_start(self):
        device = self.pc(state="active")
        self.start(device, MonitoringStart.Status.CONFIRMED, timedelta(hours=1))
        Device.objects.filter(pk=device.pk).update(is_active=False)
        self.assert_says("Monitoring not set up")

    def test_waiting_for_the_employee_to_approve(self):
        self.start(self.pc(), MonitoringStart.Status.AWAITING_CONSENT)
        self.assert_says("Waiting for employee")

    def test_confirmed_and_collecting_is_active(self):
        self.start(self.pc(state="active"), MonitoringStart.Status.CONFIRMED, timedelta(hours=1))
        self.assert_says("Monitoring active")

    def test_outside_monitoring_hours_is_paused(self):
        self.start(self.pc(state="paused_hours"), MonitoringStart.Status.CONFIRMED, timedelta(hours=1))
        self.assert_says("Monitoring paused")

    def test_a_remote_session_is_paused(self):
        self.start(self.pc(state="unsupported_session"), MonitoringStart.Status.CONFIRMED, timedelta(hours=1))
        self.assert_says("Monitoring paused")

    def test_a_start_the_agent_has_not_confirmed_is_not_active(self):
        self.start(self.pc(), MonitoringStart.Status.PENDING)
        self.assert_says("Monitoring not active")

    def test_an_ended_authorization_is_not_active_even_if_the_pc_still_says_active(self):
        self.start(self.pc(state="active"), MonitoringStart.Status.CONFIRMED, timedelta(seconds=-1))
        pills, card = self.labels()
        self.assertEqual(pills, card)
        self.assertNotIn("Monitoring active", pills)

    def test_a_connected_pc_whose_authorization_ended_says_ended(self):
        start = self.start(self.pc(), MonitoringStart.Status.CONFIRMED, timedelta(seconds=-1))
        MonitoringStart.objects.filter(pk=start.pk).update(confirmed_at=timezone.now() - timedelta(hours=8))
        self.assert_says("Monitoring ended")

    def test_a_start_that_was_never_confirmed_does_not_count_as_ended(self):
        self.start(self.pc(), MonitoringStart.Status.EXPIRED)
        self.assert_says("Monitoring not set up")

    def test_an_old_confirmed_start_on_a_revoked_pc_does_not_make_a_new_pc_ended(self):
        old = self.pc()
        start = self.start(old, MonitoringStart.Status.EXPIRED)
        MonitoringStart.objects.filter(pk=start.pk).update(confirmed_at=timezone.now())
        Device.objects.filter(pk=old.pk).update(is_active=False, name="OLD-PC")
        self.pc()
        self.assert_says("Monitoring not set up")

    def account_words(self):
        self.client.force_login(self.admin)
        page = self.client.get(reverse("dashboard_employee", args=[self.emp.pk])).content.decode()
        return [p for p in PILL.findall(page) if p in ("Active", "Deactivated", "Pending activation")]

    def test_a_person_who_has_not_activated_is_pending_not_deactivated(self):
        user, _, _ = open_invitation(self.admin, self.org_a, "new@a.test", "New Person", Role.EMPLOYEE)
        self.emp = user
        self.assertEqual(self.account_words(), ["Pending activation"])

    def test_a_deactivated_person_still_reads_deactivated(self):
        type(self.emp).objects.filter(pk=self.emp.pk).update(is_active=False)
        self.assertEqual(self.account_words(), ["Deactivated"])

    def test_the_organization_switch_is_not_labelled_as_the_persons_monitoring(self):
        self.client.force_login(self.admin)
        page = self.client.get(reverse("dashboard_employee", args=[self.emp.pk])).content.decode()
        self.assertIn("<dt>Organization monitoring</dt>", page)

    def test_an_offline_pc_is_not_active(self):
        device = self.pc(state="active")
        Device.objects.filter(pk=device.pk).update(last_seen_at=timezone.now() - timedelta(hours=2))
        self.start(device, MonitoringStart.Status.CONFIRMED, timedelta(hours=1))
        self.assert_says("Monitoring not active")

    def test_a_colleagues_monitoring_does_not_show_on_this_employee(self):
        self.start(self.pc(self.other, state="active"), MonitoringStart.Status.CONFIRMED, timedelta(hours=1))
        self.assert_says("Monitoring not set up")

    def test_the_manager_of_the_team_sees_the_same_state(self):
        self.start(self.pc(state="paused_hours"), MonitoringStart.Status.CONFIRMED, timedelta(hours=1))
        self.assert_says("Monitoring paused", viewer=self.manager)

    def test_outsiders_get_no_state(self):
        for viewer, expected in ((self.admin_b, 404), (self.emp, 403), (self.other, 403)):
            self.client.force_login(viewer)
            for name in ("dashboard_employee", "dashboard_employee_live"):
                self.assertEqual(self.client.get(reverse(name, args=[self.emp.pk])).status_code, expected)


class NeedsAttentionTests(TestCase):
    """A23: "Invitation pending" and "Activated, never signed in" are separate and each counts the right people."""

    @classmethod
    def setUpTestData(cls):
        cls.org_a, cls.org_b = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org_a)
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.org_b)
        cls.admin.last_login = timezone.now()
        cls.admin.save()

    def invite(self, email, role=Role.EMPLOYEE, admin=None):
        admin = admin or self.admin
        return open_invitation(admin, admin.organization, email, email, role)[0]

    def activated(self, email, signed_in=False, role=Role.EMPLOYEE):
        user = make_user(email, role, self.org_a)
        if signed_in:
            user.last_login = timezone.now()
            user.save()
        return user

    def dashboard(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("dashboard_organization"))
        return response, response.context["live"]

    def counts(self):
        live = self.dashboard()[1]
        return live["invitation_pending_count"], live["not_signed_in_count"]

    def test_pending_and_never_signed_in_are_counted_apart(self):
        self.invite("p1@a.test")
        self.invite("p2@a.test")
        self.invite("p3@a.test")
        self.activated("n1@a.test")
        self.activated("ok@a.test", signed_in=True)
        response, live = self.dashboard()
        self.assertEqual((live["invitation_pending_count"], live["not_signed_in_count"]), (3, 1))
        # 3 open invitations + 1 never signed in, each person once. No PC waits and none is offline.
        self.assertEqual(live["attention_count"], 4)
        page = " ".join(response.content.decode().split())
        self.assertIn("3 invitations pending: not activated yet.", page)
        self.assertIn("1 employee activated but never signed in.", page)
        self.assertNotIn("(invitation pending)", page)

    def test_only_a_pending_invitation_is_not_all_clear_and_not_called_never_signed_in(self):
        self.invite("p1@a.test")
        response, live = self.dashboard()
        page = " ".join(response.content.decode().split())
        self.assertEqual(live["attention_count"], 1)
        self.assertIn("1 invitation pending: not activated yet.", page)
        self.assertNotIn("never signed in", page)

    def test_a_deactivated_person_is_not_a_pending_invitation(self):
        user = self.activated("d@a.test")
        user.is_active = False
        user.save()
        self.assertEqual(self.counts(), (0, 0))

    def test_a_removed_person_is_not_a_pending_invitation(self):
        user = self.activated("r@a.test")
        user.memberships.update(status=MembershipStatus.ENDED, end_reason=EndReason.REMOVED)
        user.is_active = False
        user.save()
        self.assertEqual(self.counts(), (0, 0))

    def test_a_person_invited_again_after_leaving_is_counted_once(self):
        user = self.activated("back@a.test")
        user.memberships.update(status=MembershipStatus.ENDED, end_reason=EndReason.REMOVED)
        self.invite("back@a.test")
        self.assertEqual(self.counts(), (1, 0))

    def test_another_organizations_invitations_are_not_counted(self):
        self.invite("p@b.test", admin=self.admin_b)
        # The same address invited in both organizations belongs to two separate accounts.
        self.invite("same@x.test", admin=self.admin_b)
        self.activated("same@x.test", signed_in=True)
        self.assertEqual(self.counts(), (0, 0))

    def test_the_invitation_link_opens_a_list_of_exactly_the_counted_people(self):
        self.invite("p1@a.test")
        self.activated("n1@a.test")
        response, live = self.dashboard()
        url = reverse("person_list") + "?status=pending"
        self.assertIn(f'href="{url}"', response.content.decode())
        listed = self.client.get(url).content.decode()
        self.assertIn("p1@a.test", listed)
        self.assertNotIn("n1@a.test", listed)

    def test_a_pending_manager_invitation_is_counted_like_the_list_it_links_to(self):
        self.invite("newmanager@a.test", role=Role.MANAGER)
        response, live = self.dashboard()
        listed = self.client.get(reverse("person_list") + "?status=pending").content.decode()
        self.assertIn("newmanager@a.test", listed)
        self.assertEqual(live["invitation_pending_count"], 1)
