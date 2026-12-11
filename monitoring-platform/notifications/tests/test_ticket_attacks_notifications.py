"""X6 + A20 attacks: the right people only, once, with an email, and no monitoring content."""
from datetime import datetime, timedelta, timezone as dt_timezone

from django.core import mail
from django.core.management import call_command
from django.db import transaction
from django.test import Client, RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.services import activate_membership, open_invitation
from accounts.tests.factories import PASSWORD, make_org, make_super_admin, make_user
from devices.models import Device
from devices.start import give_consent, request_approval
from notifications.models import Notification
from notifications.scheduled import send_all
from notifications.services import notify

# A Tuesday, so that +/- one day stays in the same ISO week.
NOW = datetime(2026, 12, 8, 12, 0, tzinfo=dt_timezone.utc)


class NotificationAttackTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org, cls.other_org = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.admin2 = make_user("admin2@a.test", Role.ADMIN, cls.org)
        cls.gone_admin = make_user("gone@a.test", Role.ADMIN, cls.org)
        cls.gone_admin.is_active = False
        cls.gone_admin.save()
        cls.manager = make_user("m@a.test", Role.MANAGER, cls.org)
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.other_org)
        cls.employee = make_user("e@a.test", Role.EMPLOYEE, cls.org, "Eve")

    def device(self, user=None, name="PC-1", last_seen_at=None):
        user = user or self.employee
        return Device.objects.create(
            organization=user.organization,
            user=user,
            name=name,
            os_version="Windows 11",
            agent_version="0.1.0",
            credential_hash=f"hash-{user.pk}-{name}",
            credential_expires_at=NOW + timedelta(days=30),
            last_seen_at=last_seen_at,
        )

    def recipients(self, contains):
        rows = Notification.objects.filter(message__contains=contains)
        return sorted(rows.values_list("recipient__email", flat=True))

    def mailed(self, contains):
        return sorted(m.to[0] for m in mail.outbox if contains in m.subject)

    def activate(self, role=Role.EMPLOYEE, email="new@a.test"):
        _, _, code = open_invitation(self.admin, self.org, email, "Nia", role)
        request = RequestFactory().post("/activate/", secure=True)
        with self.captureOnCommitCallbacks(execute=True):
            user, error = activate_membership(request, email, code, PASSWORD)
        self.assertEqual(error, "")
        return user

    def test_accepted_invitation_goes_to_this_organizations_active_admins_only(self):
        self.activate()
        admins = ["admin2@a.test", "admin@a.test"]
        self.assertEqual(self.recipients("accepted the invitation"), admins)
        self.assertEqual(self.mailed("accepted the invitation"), admins)

    def test_a_new_admin_is_not_told_about_their_own_acceptance(self):
        self.activate(role=Role.ADMIN, email="new-admin@a.test")
        self.assertEqual(self.recipients("accepted the invitation"), ["admin2@a.test", "admin@a.test"])

    def test_a_wrong_activation_code_tells_nobody(self):
        open_invitation(self.admin, self.org, "new@a.test", "Nia", Role.EMPLOYEE)
        activate_membership(RequestFactory().post("/activate/"), "new@a.test", "00000000x", PASSWORD)
        self.assertEqual(Notification.objects.count(), 0)

    def test_employee_approval_reaches_active_admins_by_email_and_pressing_twice_adds_nothing(self):
        self.device(last_seen_at=NOW)
        with self.captureOnCommitCallbacks(execute=True):
            request_approval(self.employee, actor=self.admin, now=NOW)
            give_consent(self.employee, now=NOW)
            give_consent(self.employee, now=NOW)
        admins = ["admin2@a.test", "admin@a.test"]
        self.assertEqual(self.recipients("approved monitoring"), admins)
        self.assertEqual(self.mailed("approved monitoring"), admins)
        self.assertEqual(self.mailed("Your Admin asks"), ["e@a.test"])

    def test_a_rolled_back_change_sends_no_email_and_keeps_no_notification(self):
        with self.captureOnCommitCallbacks(execute=True):
            try:
                with transaction.atomic():
                    notify(self.employee, "Hello", "/dashboard/")
                    raise RuntimeError("the action failed")
            except RuntimeError:
                pass
        self.assertEqual((len(mail.outbox), Notification.objects.count()), (0, 0))

    def test_exactly_24_hours_silent_is_not_yet_offline_and_one_second_more_is(self):
        device = self.device(last_seen_at=NOW - timedelta(hours=24))
        send_all(now=NOW)
        self.assertEqual(self.recipients("offline"), [])
        with self.captureOnCommitCallbacks(execute=True):
            send_all(now=NOW + timedelta(seconds=1))
        self.assertEqual(self.recipients("offline"), ["admin2@a.test", "admin@a.test"])
        self.assertEqual(self.mailed("offline"), ["admin2@a.test", "admin@a.test"])
        self.assertIn(device.name, mail.outbox[-1].subject)

    def test_a_pc_that_returns_and_goes_silent_again_is_reported_again_once(self):
        device = self.device(last_seen_at=NOW - timedelta(hours=30))
        send_all(now=NOW)
        device.last_seen_at = NOW
        device.save()
        send_all(now=NOW + timedelta(hours=26))
        send_all(now=NOW + timedelta(hours=27))
        self.assertEqual(Notification.objects.filter(recipient=self.admin, message__contains="offline").count(), 2)

    def test_a_revoked_pc_is_not_reported_offline(self):
        device = self.device(last_seen_at=NOW - timedelta(days=5))
        device.is_active = False
        device.save()
        send_all(now=NOW)
        self.assertEqual(self.recipients("offline"), [])

    def test_weekly_summary_is_not_repeated_next_day_but_is_next_week(self):
        send_all(now=NOW)
        send_all(now=NOW + timedelta(days=1))
        send_all(now=NOW + timedelta(days=7))
        self.assertEqual(Notification.objects.filter(recipient=self.admin, message__contains="Weekly").count(), 2)
        self.assertEqual(self.recipients("Weekly").count("m@a.test"), 0)
        self.assertEqual(self.recipients("Weekly").count("admin@b.test"), 0)

    def test_a_pc_name_with_a_line_break_still_emails_the_admins(self):
        # The name comes from the agent, so it can hold anything. It must not silently stop the email.
        self.device(name="PC\r\nBcc: x@evil.test", last_seen_at=NOW - timedelta(days=2))
        with self.captureOnCommitCallbacks(execute=True):
            send_all(now=NOW)
        self.assertEqual(self.mailed("offline"), ["admin2@a.test", "admin@a.test"])
        self.assertTrue(all(m.bcc == [] and "x@evil.test" not in m.recipients() for m in mail.outbox))

    def test_another_users_notification_is_not_listed_even_when_searched_for(self):
        notify(self.admin2, "Private to admin two", "/dashboard/")
        self.client.force_login(self.admin)
        page = self.client.get(reverse("notification_list"), {"q": "Private", "recipient": self.admin2.pk})
        self.assertNotContains(page, "Private to admin two")

    def test_markup_in_a_name_is_shown_as_text(self):
        notify(self.admin, "<script>alert(1)</script> accepted", "/dashboard/")
        self.client.force_login(self.admin)
        self.assertNotContains(self.client.get(reverse("notification_list")), "<script>alert(1)")

    def test_super_admin_and_manager_cannot_mark_anything_read(self):
        notify(self.admin, "For admin", "/dashboard/")
        for user in (make_super_admin(), self.manager):
            self.client.force_login(user)
            self.assertEqual(self.client.post(reverse("notification_read_all")).status_code, 403)
        self.assertIsNone(Notification.objects.get().read_at)

    def test_mark_all_read_needs_a_csrf_token(self):
        notify(self.admin, "For admin", "/dashboard/")
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        self.assertEqual(client.post(reverse("notification_read_all")).status_code, 403)
        self.assertIsNone(Notification.objects.get().read_at)

    def test_the_scheduled_command_run_twice_emails_each_offline_pc_once(self):
        self.device(last_seen_at=timezone.now() - timedelta(days=2))
        with self.captureOnCommitCallbacks(execute=True):
            call_command("send_notifications")
            call_command("send_notifications")
        self.assertEqual(self.mailed("offline"), ["admin2@a.test", "admin@a.test"])
