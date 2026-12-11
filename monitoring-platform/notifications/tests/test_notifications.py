"""X6 + A20: who is told what, in the app and by email."""
from datetime import timedelta

from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from devices.models import Device
from devices.pairing import PairingError, approve_request, create_pairing_request, open_setup_window
from devices.start import give_consent, request_approval
from notifications.models import Notification
from notifications.scheduled import send_all
from notifications.services import notify

PC = {"device_name": "PC-1", "os_version": "Windows 11", "agent_version": "0.1.0"}


class NotificationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org, cls.other_org = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.other_org)
        cls.manager = make_user("m@a.test", Role.MANAGER, cls.org)
        cls.employee = make_user("e@a.test", Role.EMPLOYEE, cls.org, "Eve")
        cls.colleague = make_user("c@a.test", Role.EMPLOYEE, cls.org, "Cal")

    def device(self, user=None, **values):
        user = user or self.employee
        values = {"name": "PC-1", "credential_hash": f"hash-{user.pk}", "last_seen_at": timezone.now(), **values}
        return Device.objects.create(
            organization=user.organization,
            user=user,
            os_version="Windows 11",
            agent_version="0.1.0",
            credential_expires_at=timezone.now() + timedelta(days=30),
            **values,
        )

    def told(self):
        return sorted(Notification.objects.values_list("recipient__email", flat=True))

    def test_a_ready_pc_is_told_only_to_its_employee_and_only_once(self):
        open_setup_window(self.admin, self.employee)
        with self.captureOnCommitCallbacks(execute=True):
            create_pairing_request(PC, self.org, self.employee)
            create_pairing_request(PC, self.org, self.employee)  # the agent asks again
        self.assertEqual(self.told(), ["e@a.test"])
        self.assertEqual([m.to for m in mail.outbox], [["e@a.test"]])

    def test_no_ready_notice_without_an_open_setup_or_an_owner(self):
        create_pairing_request(PC, self.org, self.employee)
        create_pairing_request({**PC, "device_name": "IT-PC"}, self.org)
        self.assertEqual(self.told(), [])

    def test_an_it_installed_pc_is_told_to_the_only_employee_who_can_approve_it(self):
        open_setup_window(self.admin, self.employee)
        create_pairing_request(PC, self.org)
        create_pairing_request(PC, self.org)  # the agent asks again
        self.assertEqual(self.told(), ["e@a.test"])

    def test_an_it_installed_pc_is_told_to_nobody_when_two_setups_are_open(self):
        open_setup_window(self.admin, self.employee)
        open_setup_window(self.admin, self.colleague)
        create_pairing_request(PC, self.org)
        self.assertEqual(self.told(), [])

    def test_another_organizations_setup_never_receives_the_notice(self):
        open_setup_window(self.admin, self.employee)
        create_pairing_request(PC, self.other_org)
        self.assertEqual(self.told(), [])

    def test_an_approved_pc_is_told_to_this_organizations_admins_only(self):
        open_setup_window(self.admin, self.employee)
        request, _ = create_pairing_request(PC, self.org, self.employee)
        Notification.objects.all().delete()
        with self.captureOnCommitCallbacks(execute=True):
            approve_request(self.employee, request.pk)
        self.assertEqual(self.told(), ["admin@a.test"])
        notice = Notification.objects.get()
        self.assertEqual(notice.message, "Eve's PC PC-1 is connected. You can start monitoring.")
        self.assertEqual(notice.path, reverse("person_detail", args=[self.employee.pk]))
        self.assertEqual([m.to for m in mail.outbox], [["admin@a.test"]])

    def test_a_refused_approval_tells_nobody(self):
        request, _ = create_pairing_request(PC, self.org, self.employee)
        with self.assertRaises(PairingError):
            approve_request(self.employee, request.pk)  # no open setup window
        self.assertEqual(self.told(), [])

    def test_an_approval_request_goes_to_the_employee_and_the_answer_to_the_admins(self):
        self.device()
        request_approval(self.employee, actor=self.admin)
        request_approval(self.employee, actor=self.admin)
        self.assertEqual(self.told(), ["e@a.test"])
        give_consent(self.employee)
        self.assertEqual(self.told(), ["admin@a.test", "e@a.test"])

    def test_a_silent_pc_is_reported_once_after_24_hours(self):
        self.device(last_seen_at=timezone.now() - timedelta(hours=25))
        self.device(self.colleague, name="PC-2", last_seen_at=timezone.now() - timedelta(hours=23))
        send_all()
        send_all()
        notices = Notification.objects.filter(message__contains="offline")
        self.assertEqual([(n.recipient, "PC-1" in n.message) for n in notices], [(self.admin, True)])

    def test_the_weekly_summary_counts_unconnected_pcs_once_a_week(self):
        self.device()
        send_all()
        send_all()
        summaries = Notification.objects.filter(organization=self.org, message__contains="Weekly")
        self.assertEqual([n.message for n in summaries], ["Weekly setup summary: 1 of 2 employees have not connected a PC yet."])

    def test_nothing_goes_to_a_deactivated_account_or_organization(self):
        self.employee.is_active = False
        self.assertIsNone(notify(self.employee, "x", "/dashboard/"))
        self.org.is_active = False
        self.assertIsNone(notify(self.admin, "x", "/dashboard/"))

    def test_a_mail_failure_keeps_the_notification(self):
        with override_settings(EMAIL_BACKEND="missing.Backend"), self.assertLogs("notifications.services"):
            with self.captureOnCommitCallbacks(execute=True):
                notify(self.employee, "Hello", "/dashboard/")
        self.assertEqual(self.told(), ["e@a.test"])

    @override_settings(SITE_URL="https://site.example.test")
    def test_the_email_links_to_the_site(self):
        with self.captureOnCommitCallbacks(execute=True):
            notify(self.employee, "Hello", "/dashboard/")
        self.assertIn("https://site.example.test/dashboard/", mail.outbox[0].body)

    def test_each_person_sees_and_clears_only_their_own(self):
        notify(self.admin, "For admin A", "/dashboard/")
        notify(self.admin_b, "For admin B", "/dashboard/")
        self.client.force_login(self.admin)
        page = self.client.get(reverse("notification_list"))
        self.assertContains(page, "For admin A")
        self.assertNotContains(page, "For admin B")
        self.assertEqual(page.context["unread_notification_count"], 1)
        self.assertEqual(self.client.get(reverse("notification_read_all")).status_code, 405)
        self.client.post(reverse("notification_read_all"))
        self.assertIsNone(Notification.objects.get(recipient=self.admin_b).read_at)
        self.assertIsNotNone(Notification.objects.get(recipient=self.admin).read_at)

    def test_a_manager_has_no_notifications_page(self):
        self.client.force_login(self.manager)
        self.assertEqual(self.client.get(reverse("notification_list")).status_code, 403)
        self.assertNotContains(self.client.get(reverse("dashboard"), follow=True), 'class="icon-btn bell"')
