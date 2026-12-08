"""UX-60: a person's setup state lives on the People list, and the Deployment table lists PCs.

Each test is written from the rule: one home per object, the count and the list agree, and no
organization sees another organization's people or PCs.
"""
import secrets
from datetime import timedelta

from django.conf import settings
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from audit.models import AuditLog
from devices.models import Device, PairingRequest, SetupWindow
from devices.pairing import open_setup_window
from devices.services import people_setup_states


def make_pc(user, last_seen=None, error="", active=True, name="Test PC"):
    return Device.objects.create(
        organization=user.organization,
        user=user,
        name=name,
        os_version="Windows 11",
        agent_version="0.1.0",
        credential_hash=secrets.token_hex(32),
        credential_expires_at=timezone.now() + timedelta(days=30),
        last_seen_at=last_seen,
        last_error_code=error,
        is_active=active,
    )


def make_request(organization, name, minutes_left=10):
    return PairingRequest.objects.create(
        poll_token_hash=secrets.token_hex(32),
        device_name=name,
        os_version="Windows 11",
        agent_version="0.1.0",
        organization=organization,
        expires_at=timezone.now() + timedelta(minutes=minutes_left),
    )


class SetupStateLabelTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("State Org")
        cls.other = make_org("Other Org")
        cls.admin = make_user("admin@state.test", Role.ADMIN, cls.org)
        cls.manager = make_user("mgr@state.test", Role.MANAGER, cls.org)
        cls.none = make_user("none@state.test", Role.EMPLOYEE, cls.org, "Nora None")
        cls.linked = make_user("linked@state.test", Role.EMPLOYEE, cls.org, "Liam Linked")
        cls.fresh = make_user("fresh@state.test", Role.EMPLOYEE, cls.org, "Fay Fresh")
        cls.stale = make_user("stale@state.test", Role.EMPLOYEE, cls.org, "Stan Stale")
        cls.broken = make_user("broken@state.test", Role.EMPLOYEE, cls.org, "Bea Broken")
        cls.foreign = make_user("foreign@state.test", Role.EMPLOYEE, cls.other, "Fox Foreign")
        now = timezone.now()
        make_pc(cls.fresh, last_seen=now)
        make_pc(cls.stale, last_seen=now - timedelta(seconds=settings.DEVICE_ONLINE_SECONDS + 600))
        make_pc(cls.broken, last_seen=now, error="credential_rejected")
        make_pc(cls.foreign, last_seen=None)
        SetupWindow.objects.create(
            organization=cls.org,
            user=cls.linked,
            opened_by=cls.admin,
            opened_at=now,
            expires_at=now + timedelta(hours=1),
        )

    def states(self, people):
        return people_setup_states(self.org, people)

    def test_each_employee_gets_the_label_their_records_support(self):
        states = self.states([self.none, self.linked, self.fresh, self.stale, self.broken])
        self.assertEqual(states[self.none.pk], "Not set up")
        self.assertEqual(states[self.linked.pk], "Setup link sent")
        self.assertEqual(states[self.fresh.pk], "Connected")
        self.assertEqual(states[self.stale.pk], "Offline")
        self.assertEqual(states[self.broken.pk], "Error")

    def test_managers_get_no_label_because_they_have_no_pc(self):
        self.assertNotIn(self.manager.pk, self.states([self.manager]))

    def test_another_organization_pc_never_changes_this_label(self):
        # Fox has a PC, but in another organization. Seen from this organization, Fox has no PC.
        self.assertEqual(self.states([self.foreign])[self.foreign.pk], "Not set up")

    def test_the_people_list_shows_the_label_for_each_person(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("person_list"))
        self.assertContains(response, "Setup link sent")
        self.assertContains(response, "Not set up")

    def test_the_people_list_connection_filter_is_the_dashboard_count(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("person_list") + "?connection=not_connected")
        names = {p.full_name for p in response.context["listing"]["page"]}
        self.assertEqual(names, {"Nora None", "Liam Linked", "Stan Stale"})
        self.assertNotIn("Fay Fresh", names)
        self.assertNotIn("Bea Broken", names)  # a PC that reports an error but was seen lately is still connected

    def test_the_connection_filter_never_lists_managers_or_another_organization(self):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("person_list") + "?connection=not_connected")
        names = {p.full_name for p in response.context["listing"]["page"]}
        self.assertNotIn("Fox Foreign", names)
        self.assertNotIn(self.manager.full_name, names)

    def test_a_manager_cannot_open_the_people_list_at_all(self):
        self.client.force_login(self.manager)
        response = self.client.get(reverse("person_list"))
        self.assertEqual(response.status_code, 403)


class WaitingPcRowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Wait Org")
        cls.other = make_org("Wait Other")
        cls.admin = make_user("admin@wait.test", Role.ADMIN, cls.org)

    def setUp(self):
        self.client.force_login(self.admin)

    def waiting_names(self):
        response = self.client.get(reverse("deployment"), {"connection": "pairing_pending"}, secure=True)
        return [row["device_name"] for row in response.context["rows"]]

    def test_a_pending_unexpired_request_of_this_org_is_a_waiting_row(self):
        make_request(self.org, "Office PC")
        self.assertEqual(self.waiting_names(), ["Office PC"])

    def test_an_expired_request_is_not_listed(self):
        make_request(self.org, "Old PC", minutes_left=-5)
        self.assertEqual(self.waiting_names(), [])

    def test_another_organizations_request_is_never_listed(self):
        make_request(self.other, "Their PC")
        self.assertEqual(self.waiting_names(), [])

    def test_the_waiting_count_on_the_dashboard_matches_the_rows(self):
        make_request(self.org, "One")
        make_request(self.org, "Two")
        dashboard = self.client.get(reverse("dashboard_organization"), secure=True)
        self.assertContains(dashboard, "2 PCs waiting for an employee to approve.")
        self.assertEqual(len(self.waiting_names()), 2)


class SetupButtonTests(TestCase):
    """The person page is the only place with setup actions, so each one must be reachable there."""

    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Button Org")
        cls.admin = make_user("admin@button.test", Role.ADMIN, cls.org)
        cls.emp = make_user("emp@button.test", Role.EMPLOYEE, cls.org, "Emma Button")

    def setUp(self):
        self.client.force_login(self.admin)

    def pages(self):
        for name in ("person_detail", "person_setup_status"):
            yield self.client.get(reverse(name, args=[self.emp.pk]))

    def test_an_employee_with_no_pc_can_be_sent_a_setup_link(self):
        action = reverse("monitoring_setup_start", args=[self.emp.pk])
        for page in self.pages():
            self.assertContains(page, action)
            self.assertContains(page, "Send setup link</button>")
            self.assertNotContains(page, "Resend link")

    def test_while_the_window_is_open_the_button_says_resend(self):
        open_setup_window(self.admin, self.emp)
        for page in self.pages():
            self.assertContains(page, "Resend link</button>")
            self.assertNotContains(page, "Send setup link</button>")

    def test_an_approved_pc_replaces_the_link_button_with_a_confirmed_start(self):
        make_pc(self.emp, last_seen=timezone.now())
        for page in self.pages():
            self.assertNotContains(page, reverse("monitoring_setup_start", args=[self.emp.pk]))
            self.assertContains(page, 'data-confirm="Monitoring starts on the PC of Emma Button without asking them. Their dashboard shows that it is on. The PC must check in within 10 minutes. To stop it before the monitoring time ends, revoke the PC."')

    def test_an_inactive_employee_gets_no_button_label_or_set_up_link(self):
        self.emp.is_active = False
        self.emp.save(update_fields=["is_active"])
        for page in self.pages():
            self.assertNotContains(page, reverse("monitoring_setup_start", args=[self.emp.pk]))
        listing = self.client.get(reverse("person_list"))
        self.assertNotContains(listing, "Not set up")
        self.assertNotContains(listing, "Set up Emma Button")

    def test_the_set_up_link_is_offered_only_while_setup_is_unfinished(self):
        self.assertContains(self.client.get(reverse("person_list")), "Set up Emma Button")
        make_pc(self.emp, last_seen=None)
        page = self.client.get(reverse("person_list"))
        self.assertContains(page, "Offline")
        self.assertNotContains(page, "Set up Emma Button")

    def test_a_waiting_pc_row_names_no_employee_and_offers_no_person_link(self):
        make_request(self.org, "Mystery PC")
        page = self.client.get(reverse("deployment"), secure=True)
        row = page.context["rows"][0]
        self.assertEqual((row["name"], row["person_url"], row["url"]), ("Not approved yet", "", ""))
        self.assertContains(page, "Send a setup link from the employee")


class ResendAndScopeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Resend Org")
        cls.old_org = make_org("Old Org")
        cls.admin = make_user("admin@resend.test", Role.ADMIN, cls.org)
        cls.emp = make_user("emp@resend.test", Role.EMPLOYEE, cls.org, "Remy Resend")
        cls.second = make_user("second@resend.test", Role.EMPLOYEE, cls.org, "Sia Second")

    def setUp(self):
        self.client.force_login(self.admin)

    def send(self, person):
        return self.client.post(reverse("monitoring_setup_start", args=[person.pk]), follow=True)

    def test_resend_sends_a_second_email_and_keeps_one_window_with_a_new_time(self):
        self.send(self.emp)
        SetupWindow.objects.update(expires_at=timezone.now() + timedelta(seconds=30))
        response = self.send(self.emp)
        self.assertEqual(len(mail.outbox), 2)
        self.assertContains(response, "was emailed a sign-in link")
        window = SetupWindow.objects.get()
        self.assertGreater(window.expires_at, timezone.now() + timedelta(minutes=1))
        self.assertEqual(AuditLog.objects.filter(action="monitoring_setup.started").count(), 2)

    def test_another_employee_still_cannot_open_a_second_window(self):
        self.send(self.emp)
        response = self.send(self.second)
        self.assertContains(response, "Another setup is still open")
        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(SetupWindow.objects.get().user, self.emp)

    def test_records_from_the_persons_old_organization_do_not_show_on_the_card(self):
        now = timezone.now()
        SetupWindow.objects.create(
            organization=self.old_org, user=self.emp, opened_by=self.admin, opened_at=now,
            expires_at=now + timedelta(hours=1),
        )
        pc = make_pc(self.emp, last_seen=now)
        Device.objects.filter(pk=pc.pk).update(organization=self.old_org)
        page = self.client.get(reverse("person_setup_status", args=[self.emp.pk]))
        self.assertContains(page, "Send setup link</button>")
        self.assertNotContains(page, "<strong>Done.</strong>")
        self.assertEqual(people_setup_states(self.org, [self.emp])[self.emp.pk], "Not set up")

    def test_the_card_does_not_refresh_while_a_confirmation_is_open(self):
        page = self.client.get(reverse("person_setup_status", args=[self.emp.pk]))
        self.assertContains(page, "every 10s [!document.querySelector('.modal-backdrop')]")
