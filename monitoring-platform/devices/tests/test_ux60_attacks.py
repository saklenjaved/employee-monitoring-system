"""UX-60 attacks: per-PC rows, the setup actions on the person page, and what the employee can see.

Expected values come from the ticket and the owner's decision, not from the code:
the Deployment table has one row per PC and each row describes that PC; setup actions are Admin-only
and organization-bound; and when an Admin starts monitoring without asking, the employee can still see it.
"""
import importlib
import secrets
from datetime import timedelta
from unittest import mock

from django.conf import settings
from django.apps import apps
from django.core import mail
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.tests.factories import make_org, make_super_admin, make_user
from analytics.services import recent_activity_feed
from audit.models import AuditLog
from devices.models import Device, MonitoringStart, PairingRequest, SetupWindow
from devices.pairing import issue_install_token, open_setup_window, organization_for_token
from devices.services import sync_status
from devices.start import confirm_start, monitoring_status, request_approval, request_start, start_instruction


def make_pc(user, name="PC", seen_seconds_ago=0, state=""):
    """A registered PC. seen_seconds_ago=None means it never checked in."""
    now = timezone.now()
    return Device.objects.create(
        organization=user.organization,
        user=user,
        name=name,
        os_version="Windows 11",
        agent_version="0.1.0",
        credential_hash=secrets.token_hex(32),
        credential_expires_at=now + timedelta(days=30),
        last_seen_at=None if seen_seconds_ago is None else now - timedelta(seconds=seen_seconds_ago),
        monitoring_state=state,
    )


def start_and_confirm(user):
    """An Admin start that the agent on the user's current PC confirmed."""
    start, _ = request_start(user)
    confirm_start(start.device, start.id)
    return start


class PcRowTests(TestCase):
    """One row per PC. A row must describe its own PC, not the person's other PC."""

    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Rows Org")
        cls.admin = make_user("admin@rows.test", Role.ADMIN, cls.org)
        cls.emp = make_user("emp@rows.test", Role.EMPLOYEE, cls.org, "Tara Twopcs")

    def rows(self, **params):
        self.client.force_login(self.admin)
        response = self.client.get(reverse("deployment"), params, secure=True)
        return {row["device_name"]: row for row in response.context["rows"]}

    def approve_now(self, device):
        now = timezone.now()
        PairingRequest.objects.create(
            poll_token_hash=secrets.token_hex(32),
            device_name=device.name,
            os_version="Windows 11",
            agent_version="0.1.0",
            organization=self.org,
            status=PairingRequest.Status.APPROVED,
            approved_by=device.user,
            approved_at=now,
            device=device,
            expires_at=now + timedelta(minutes=10),
        )

    def test_a_new_pc_being_connected_does_not_turn_the_old_offline_pc_into_connecting(self):
        make_pc(self.emp, "Old desktop", seen_seconds_ago=3 * 24 * 3600)
        self.approve_now(make_pc(self.emp, "New laptop", seen_seconds_ago=None))
        rows = self.rows()
        self.assertEqual(rows["New laptop"]["stage"], "connecting")
        self.assertEqual(rows["Old desktop"]["stage"], "offline")

    def test_the_connecting_filter_lists_only_the_pc_that_is_connecting(self):
        make_pc(self.emp, "Old desktop", seen_seconds_ago=3 * 24 * 3600)
        self.approve_now(make_pc(self.emp, "New laptop", seen_seconds_ago=None))
        self.assertEqual(sorted(self.rows(connection="connecting")), ["New laptop"])

    def test_a_row_never_tells_the_admin_to_click_a_button_the_person_page_does_not_have(self):
        make_pc(self.emp, "Spare", seen_seconds_ago=120)
        make_pc(self.emp, "Main", seen_seconds_ago=0, state="active")
        start_and_confirm(self.emp)  # goes to "Main", the PC seen last
        rows = self.rows()
        self.assertEqual(rows["Main"]["monitor_label"], "Monitoring active")
        page = self.client.get(reverse("person_detail", args=[self.emp.pk]))
        has_button = "Start monitoring</button>" in page.content.decode()
        told_to_click = "click Start monitoring" in rows["Spare"]["next_text"]
        self.assertFalse(told_to_click and not has_button, rows["Spare"]["next_text"])


class EmployeeSeesMonitoringTests(TestCase):
    """The employee is no longer asked, so their dashboard is the place that tells them."""

    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("See Org")
        cls.admin = make_user("admin@see.test", Role.ADMIN, cls.org)
        cls.emp = make_user("emp@see.test", Role.EMPLOYEE, cls.org, "Sam Sees")

    def admin_starts(self):
        self.client.force_login(self.admin)
        return self.client.post(reverse("admin_monitoring_start", args=[self.emp.pk]))

    def my_dashboard(self):
        self.client.force_login(self.emp)
        return self.client.get(reverse("dashboard_me"))

    def test_after_an_admin_start_the_employee_sees_starting_and_is_asked_nothing(self):
        make_pc(self.emp)
        self.admin_starts()
        page = self.my_dashboard()
        self.assertContains(page, "<strong>Starting.</strong>")
        self.assertNotContains(page, reverse("monitoring_start"))
        self.assertNotContains(page, "Approve &amp; Start Monitoring")

    def test_after_the_agent_confirms_the_employee_sees_monitoring_on(self):
        pc = make_pc(self.emp, state="active")
        self.admin_starts()
        confirm_start(pc, MonitoringStart.objects.get().id)
        self.assertContains(self.my_dashboard(), "Monitoring on")

    def test_a_start_sent_to_an_offline_pc_is_visible_to_the_employee(self):
        make_pc(self.emp, seen_seconds_ago=3600)
        self.admin_starts()
        self.assertContains(self.my_dashboard(), "Monitoring was started, but your PC has not been seen lately.")

    def test_a_second_pc_seen_later_does_not_hide_that_the_first_is_being_monitored(self):
        monitored = make_pc(self.emp, "Laptop", state="active")
        start_and_confirm(self.emp)
        self.assertIsNotNone(start_instruction(monitored))  # the agent on Laptop is told to collect
        Device.objects.filter(pk=monitored.pk).update(last_seen_at=timezone.now() - timedelta(seconds=60))
        make_pc(self.emp, "Desktop", seen_seconds_ago=0)  # checked in a minute after Laptop, never started
        page = self.my_dashboard()
        self.assertNotContains(page, "Monitoring has not started")
        self.assertContains(page, "Monitoring on")


class SetupActionAccessTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Act Org")
        cls.other = make_org("Act Other")
        cls.admin = make_user("admin@act.test", Role.ADMIN, cls.org)
        cls.other_admin = make_user("admin@actother.test", Role.ADMIN, cls.other)
        cls.manager = make_user("mgr@act.test", Role.MANAGER, cls.org)
        cls.colleague = make_user("col@act.test", Role.EMPLOYEE, cls.org)
        cls.emp = make_user("emp@act.test", Role.EMPLOYEE, cls.org, "Ada Act")

    def assert_nothing_happened(self):
        self.assertEqual(len(mail.outbox), 0)
        self.assertFalse(SetupWindow.objects.exists())
        self.assertFalse(MonitoringStart.objects.exists())
        self.assertFalse(
            AuditLog.objects.filter(
                action__in=["monitoring_setup.started", "setup_window.opened", "monitoring.start_requested"]
            ).exists()
        )

    def post(self, name, person, data=None):
        return self.client.post(reverse(name, args=[person.pk]), data or {})

    def test_another_organizations_admin_cannot_send_a_setup_link_even_naming_the_organization(self):
        self.client.force_login(self.other_admin)
        response = self.post("monitoring_setup_start", self.emp, {"organization_id": self.org.pk})
        self.assertEqual(response.status_code, 404)
        self.assert_nothing_happened()

    def test_managers_employees_and_the_super_admin_cannot_send_a_setup_link(self):
        for user in (self.manager, self.colleague, self.emp, make_super_admin()):
            with self.subTest(user=user.email):
                self.client.force_login(user)
                self.assertEqual(self.post("monitoring_setup_start", self.emp).status_code, 403)
        self.assert_nothing_happened()

    def test_an_anonymous_post_sends_nothing(self):
        response = self.post("monitoring_setup_start", self.emp)
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("login"), response["Location"])
        self.assert_nothing_happened()

    def test_opening_either_action_url_with_get_does_nothing(self):
        make_pc(self.colleague)
        self.client.force_login(self.admin)
        for name, person in (("monitoring_setup_start", self.emp), ("admin_monitoring_start", self.colleague)):
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name, args=[person.pk])).status_code, 405)
        self.assert_nothing_happened()

    def test_a_manager_cannot_be_sent_a_setup_link_or_have_monitoring_started(self):
        make_pc(self.manager)
        self.client.force_login(self.admin)
        self.post("monitoring_setup_start", self.manager)
        self.post("admin_monitoring_start", self.manager)
        self.assert_nothing_happened()

    def test_a_deactivated_employee_cannot_be_sent_a_link_or_started_from_a_stale_tab(self):
        make_pc(self.emp)
        self.emp.is_active = False
        self.emp.save(update_fields=["is_active"])
        self.client.force_login(self.admin)
        self.post("monitoring_setup_start", self.emp)
        self.post("admin_monitoring_start", self.emp)
        self.assert_nothing_happened()


class ResendEdgeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Edge Org")
        cls.admin = make_user("admin@edge.test", Role.ADMIN, cls.org)
        cls.emp = make_user("emp@edge.test", Role.EMPLOYEE, cls.org, "Eli Edge")
        cls.second = make_user("second@edge.test", Role.EMPLOYEE, cls.org, "Suri Second")

    def send(self, person):
        self.client.force_login(self.admin)
        return self.client.post(reverse("monitoring_setup_start", args=[person.pk]), follow=True)

    def test_resend_restarts_the_full_window_from_the_resend(self):
        full = timedelta(minutes=settings.SETUP_WINDOW_MINUTES)
        almost_over = full - timedelta(minutes=1)
        opened = timezone.now() - almost_over
        open_setup_window(self.admin, self.emp, now=opened)
        again = opened + almost_over
        window, error = open_setup_window(self.admin, self.emp, now=again)
        self.assertIsNone(error)
        self.assertEqual(SetupWindow.objects.get().expires_at, again + full)
        self.assertEqual(window.opened_at, opened)

    def test_resend_does_not_break_the_installer_the_employee_already_downloaded(self):
        window, _ = open_setup_window(self.admin, self.emp)
        token = issue_install_token(window)
        self.send(self.emp)
        self.assertEqual(organization_for_token(token), self.org)

    def test_a_stale_resend_after_expiry_is_refused_when_someone_else_now_holds_the_window(self):
        open_setup_window(self.admin, self.emp, now=timezone.now() - timedelta(hours=2))
        self.send(self.second)
        mail.outbox.clear()
        response = self.send(self.emp)
        self.assertContains(response, "Another setup is still open")
        self.assertEqual(len(mail.outbox), 0)
        self.assertEqual(SetupWindow.objects.get(closed_at__isnull=True).user, self.second)

    def test_a_failed_email_claims_no_success_and_logs_no_address(self):
        with mock.patch("devices.services.send_mail", side_effect=OSError("smtp down for emp@edge.test")):
            with self.assertLogs("devices", level="WARNING") as logs:
                response = self.send(self.emp)
        self.assertContains(response, "The email could not be sent")
        self.assertNotContains(response, "was emailed a sign-in link")
        self.assertNotIn("emp@edge.test", "\n".join(logs.output))
        entry = AuditLog.objects.get(action="monitoring_setup.started")
        self.assertEqual(entry.detail, "email failed")


class NotConnectedPagingTests(TestCase):
    def test_all_27_people_the_dashboard_counts_are_reachable_through_the_pages_of_its_link(self):
        org = make_org("Paging Org")
        admin = make_user("admin@page.test", Role.ADMIN, org)
        expected = {make_user(f"p{n:02}@page.test", Role.EMPLOYEE, org).email for n in range(27)}
        make_pc(make_user("online@page.test", Role.EMPLOYEE, org))
        self.client.force_login(admin)
        dashboard = self.client.get(reverse("dashboard_organization"), secure=True)
        self.assertContains(dashboard, "27 active people with no PC set up.")

        first = self.client.get(reverse("person_list"), {"connection": "not_connected"})
        listing = first.context["listing"]
        self.assertIn("connection=not_connected", listing["querystring"])
        second = self.client.get(reverse("person_list") + f"?{listing['querystring']}&page=2")
        seen = [p.email for page in (first, second) for p in page.context["listing"]["page"]]
        self.assertEqual(len(seen), 27)
        self.assertEqual(set(seen), expected)


class MonitoredPcWinsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Win Org")
        cls.admin = make_user("admin@win.test", Role.ADMIN, cls.org)
        cls.emp = make_user("emp@win.test", Role.EMPLOYEE, cls.org, "Wren Win")

    def test_approving_a_second_pc_does_not_replace_monitoring_on_with_connecting(self):
        make_pc(self.emp, "Laptop", state="active")
        start_and_confirm(self.emp)
        desktop = make_pc(self.emp, "Desktop", seen_seconds_ago=None)
        now = timezone.now()
        PairingRequest.objects.create(
            poll_token_hash=secrets.token_hex(32), device_name="Desktop", os_version="Windows 11",
            agent_version="0.1.0", organization=self.org, status=PairingRequest.Status.APPROVED,
            approved_by=self.emp, approved_at=now, device=desktop, expires_at=now + timedelta(minutes=10),
        )
        self.client.force_login(self.emp)
        page = self.client.get(reverse("dashboard_me"))
        self.assertContains(page, "Monitoring on")
        self.assertNotContains(page, "is approved.</strong>")

    def test_the_card_for_a_manager_offers_no_setup_link(self):
        manager = make_user("mgr@win.test", Role.MANAGER, self.org)
        self.client.force_login(self.admin)
        page = self.client.get(reverse("person_setup_status", args=[manager.pk]))
        self.assertNotContains(page, reverse("monitoring_setup_start", args=[manager.pk]))


class ReviewFindingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Review Org")
        cls.admin = make_user("admin@review.test", Role.ADMIN, cls.org)
        cls.emp = make_user("emp@review.test", Role.EMPLOYEE, cls.org, "Rae Review")

    def test_the_confirmed_start_is_not_recorded_as_the_employees_own_action(self):
        make_pc(self.emp, state="active")
        start_and_confirm(self.emp)
        entry = AuditLog.objects.get(action="monitoring.started")
        self.assertEqual((entry.actor, entry.actor_email, entry.organization), (None, "", self.org))

    def test_a_start_on_its_way_to_one_pc_is_not_hidden_by_another_checking_in(self):
        laptop = make_pc(self.emp, "Laptop")
        request_start(self.emp)
        Device.objects.filter(pk=laptop.pk).update(last_seen_at=timezone.now() - timedelta(seconds=60))
        make_pc(self.emp, "Desktop")
        self.assertEqual(monitoring_status(self.emp), "starting")

    def test_the_card_details_come_from_the_monitored_pc(self):
        laptop = make_pc(self.emp, "Laptop", state="active")
        start_and_confirm(self.emp)
        Device.objects.filter(pk=laptop.pk).update(
            last_seen_at=timezone.now() - timedelta(seconds=60), focus_app="monitored.exe"
        )
        desktop = make_pc(self.emp, "Desktop")
        Device.objects.filter(pk=desktop.pk).update(focus_app="other.exe")
        self.assertEqual(sync_status(self.emp)["focus_app"], "monitored.exe")

    def test_the_migration_closes_requests_that_still_wait_for_the_employee(self):
        make_pc(self.emp)
        waiting, _ = request_approval(self.emp, actor=self.admin)
        migration = importlib.import_module("devices.migrations.0010_close_waiting_approvals")
        migration.close_waiting_approvals(apps, None)
        waiting.refresh_from_db()
        self.assertEqual(waiting.status, MonitoringStart.Status.EXPIRED)
        self.assertEqual(monitoring_status(self.emp), "ready_to_start")

    def test_a_connected_person_sees_no_leftover_next_step_and_an_inactive_one_no_step(self):
        self.client.force_login(self.admin)
        url = reverse("person_setup_status", args=[self.emp.pk])
        make_pc(self.emp, seen_seconds_ago=3600)
        request_start(self.emp)
        page = self.client.get(url)
        self.assertNotContains(page, "Next:")
        self.assertContains(page, "Start sent, but the PC has not been seen lately.")
        self.emp.is_active = False
        self.emp.save(update_fields=["is_active"])
        page = self.client.get(url)
        self.assertNotContains(page, "Next:")
        self.assertContains(page, "once this account is active")


class ReviewerReportTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Report Org")
        cls.admin = make_user("admin@report.test", Role.ADMIN, cls.org, "Ada Admin")
        cls.emp = make_user("emp@report.test", Role.EMPLOYEE, cls.org, "Rob Report")

    def setUp(self):
        self.client.force_login(self.admin)

    def test_the_activity_feed_names_the_admin_who_started_monitoring(self):
        make_pc(self.emp)
        self.client.post(reverse("admin_monitoring_start", args=[self.emp.pk]))
        texts = [row["text"] for row in recent_activity_feed(self.org)]
        self.assertIn("Ada Admin started monitoring for Rob Report", texts)

    def test_a_start_waiting_for_an_offline_pc_offers_no_second_start(self):
        make_pc(self.emp, seen_seconds_ago=3600)
        request_start(self.emp)
        page = self.client.get(reverse("person_setup_status", args=[self.emp.pk]))
        self.assertNotContains(page, reverse("admin_monitoring_start", args=[self.emp.pk]))

    def test_a_pc_waiting_for_approval_is_not_counted_as_a_pc_of_the_employee(self):
        open_setup_window(self.admin, self.emp)
        PairingRequest.objects.create(
            organization=self.org, device_name="New PC", os_version="Windows 11", agent_version="0.1.0",
            expires_at=timezone.now() + timedelta(minutes=5),
            poll_token_hash=secrets.token_hex(32),
        )
        page = self.client.get(reverse("deployment"))
        self.assertEqual(page.context["summary"]["installed"], 0)
        self.assertContains(page, '<span class="tile-value">0</span><span class="tile-label">Employees with a PC</span>')

    def test_setup_and_monitoring_columns_read_the_same_pc(self):
        laptop = make_pc(self.emp, "Laptop", state="active")
        start_and_confirm(self.emp)
        Device.objects.filter(pk=laptop.pk).update(last_seen_at=timezone.now() - timedelta(seconds=60))
        desktop = make_pc(self.emp, "Desktop")
        Device.objects.filter(pk=desktop.pk).update(last_error_code="boom")
        page = self.client.get(reverse("person_list"))
        person = next(p for p in page.context["listing"]["page"] if p.pk == self.emp.pk)
        self.assertEqual(person.setup_state, "Connected")
