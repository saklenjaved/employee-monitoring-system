"""ENV-4 gap tests: every invitation-send failure path, with real Brevo failures, other roles and no leaks."""
import io
import urllib.error
from unittest import mock

from django.contrib.messages import get_messages
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from accounts.models import Membership, MembershipStatus, Role, User
from accounts.services import open_invitation
from accounts.tests.factories import make_org, make_super_admin, make_user
from audit.models import AuditLog

REASON = "The server log shows the reason."
SEND = "accounts.services.send_mail"
URLOPEN = "config.brevo_email.urllib.request.urlopen"
BREVO = {"EMAIL_BACKEND": "config.brevo_email.BrevoEmailBackend", "BREVO_API_KEY": "test-key-not-real"}


def texts(response):
    return [str(m) for m in response.context["messages"]]


def brevo_refusal(status=401):
    body = b'{"code": "unauthorized", "message": "Key not valid"}'
    return urllib.error.HTTPError("https://api.brevo.com", status, "Error", {}, io.BytesIO(body))


class FailurePathTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Acme")
        cls.other_org = make_org("Rival")
        cls.admin = make_user("admin@acme.test", Role.ADMIN, cls.org)
        cls.other_admin = make_user("admin@rival.test", Role.ADMIN, cls.other_org)
        cls.manager_invite, _, _ = open_invitation(cls.admin, cls.org, "mgr@acme.test", "Mgr", Role.MANAGER)
        cls.employee_invite, _, _ = open_invitation(cls.admin, cls.org, "emp@acme.test", "Emp", Role.EMPLOYEE)
        cls.super_admin = make_super_admin()
        cls.admin_invite, _, _ = open_invitation(cls.super_admin, cls.org, "pa@acme.test", "PA", Role.ADMIN)

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)

    def test_creating_a_manager_with_a_real_brevo_refusal_shows_the_reason_sentence(self):
        self.client.force_login(self.admin)
        data = {"email": "m2@acme.test", "full_name": "M Two", "role": Role.MANAGER.value}
        with override_settings(**BREVO), mock.patch(URLOPEN, side_effect=brevo_refusal()):
            with self.assertLogs("config.brevo_email", level="WARNING"):
                response = self.client.post(reverse("person_create"), data, follow=True)
        message = " ".join(texts(response))
        self.assertIn("could not be sent", message)
        self.assertIn(REASON, message)
        self.assertTrue(User.objects.filter(email="m2@acme.test").exists())  # invitation kept

    def test_resending_to_a_manager_with_a_network_failure_shows_the_reason_sentence(self):
        self.client.force_login(self.admin)
        error = urllib.error.URLError(TimeoutError("timed out"))
        with override_settings(**BREVO), mock.patch(URLOPEN, side_effect=error):
            with self.assertLogs("config.brevo_email", level="WARNING"):
                response = self.client.post(reverse("person_resend_invite", args=[self.manager_invite.pk]), follow=True)
        self.assertIn(REASON, " ".join(texts(response)))

    def test_super_admin_resend_with_a_brevo_refusal_shows_the_reason_sentence(self):
        self.client.force_login(self.super_admin)
        with override_settings(**BREVO), mock.patch(URLOPEN, side_effect=brevo_refusal(400)):
            with self.assertLogs("config.brevo_email", level="WARNING"):
                response = self.client.post(
                    reverse("organization_admin_resend_invite", args=[self.admin_invite.pk]), follow=True
                )
        self.assertIn(REASON, " ".join(texts(response)))

    def test_failure_message_never_leaks_brevo_text_key_or_code(self):
        self.client.force_login(self.admin)
        with override_settings(**BREVO), mock.patch(URLOPEN, side_effect=brevo_refusal()):
            with self.assertLogs("config.brevo_email", level="WARNING"):
                response = self.client.post(reverse("person_resend_invite", args=[self.employee_invite.pk]), follow=True)
        page = response.content.decode()
        for secret in ("test-key-not-real", "Key not valid", "unauthorized", "Traceback", "HTTP Error"):
            self.assertNotIn(secret, page)

    def test_failed_resend_writes_no_resent_audit_entry(self):
        self.client.force_login(self.admin)
        with mock.patch(SEND, side_effect=OSError("down")):
            self.client.post(reverse("person_resend_invite", args=[self.employee_invite.pk]))
        self.assertFalse(AuditLog.objects.filter(action="membership.invite_resent").exists())

    def test_failed_create_keeps_a_pending_invitation_and_the_failure_is_logged_without_the_address(self):
        self.client.force_login(self.super_admin)
        data = {"email": "newboss@acme.test", "full_name": "Boss"}
        with mock.patch(SEND, side_effect=OSError("smtp-secret-detail")):
            with self.assertLogs("accounts.services", level="ERROR") as logs:
                self.client.post(reverse("organization_admin_create", args=[self.org.pk]), data)
        self.assertTrue(
            Membership.objects.filter(user__email="newboss@acme.test", status=MembershipStatus.PENDING).exists()
        )
        first_line = logs.records[0].getMessage()
        self.assertNotIn("newboss@acme.test", first_line)

    def test_a_hostile_name_or_address_in_the_failure_message_is_escaped(self):
        # The address is echoed in the message, so the page must escape it.
        hostile = self.employee_invite
        User.objects.filter(pk=hostile.pk).update(email="x<script>alert(1)</script>@acme.test")
        self.client.force_login(self.admin)
        with mock.patch(SEND, side_effect=OSError("down")):
            response = self.client.post(reverse("person_resend_invite", args=[hostile.pk]), follow=True)
        self.assertNotIn("<script>alert(1)</script>", response.content.decode())

    def test_other_organizations_admin_cannot_resend_and_sees_no_failure_message(self):
        self.client.force_login(self.other_admin)
        with mock.patch(SEND, side_effect=OSError("down")) as send:
            response = self.client.post(reverse("person_resend_invite", args=[self.employee_invite.pk]))
        self.assertEqual(response.status_code, 404)
        send.assert_not_called()

    def test_a_manager_cannot_resend_and_no_mail_is_attempted(self):
        manager = make_user("boss@acme.test", Role.MANAGER, self.org)
        self.client.force_login(manager)
        with mock.patch(SEND, side_effect=OSError("down")) as send:
            response = self.client.post(reverse("person_resend_invite", args=[self.employee_invite.pk]))
        self.assertNotEqual(response.status_code, 200)
        send.assert_not_called()

    def test_the_reason_sentence_is_not_on_validation_or_rate_limit_errors(self):
        self.client.force_login(self.admin)
        with mock.patch("accounts.services.too_many", return_value=True):
            response = self.client.post(reverse("person_resend_invite", args=[self.employee_invite.pk]), follow=True)
        self.assertNotIn(REASON, " ".join(texts(response)))
