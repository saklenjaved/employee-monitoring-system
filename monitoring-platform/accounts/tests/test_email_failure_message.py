"""ENV-4: every invitation-email failure message tells the user where the reason is (the server log)."""
from unittest import mock

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.services import open_invitation
from accounts.tests.factories import make_org, make_super_admin, make_user

REASON = "The server log shows the reason."
SEND = "accounts.services.send_mail"


def page_text(response):
    return " ".join(str(message) for message in response.context["messages"])


class InvitationEmailFailureTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Acme")
        cls.admin = make_user("admin@acme.test", Role.ADMIN, cls.org)
        cls.employee, _, _ = open_invitation(cls.admin, cls.org, "new@acme.test", "New Person", Role.EMPLOYEE)
        cls.super_admin = make_super_admin()
        cls.pending_admin, _, _ = open_invitation(cls.super_admin, cls.org, "pending@acme.test", "Pending", Role.ADMIN)

    def setUp(self):
        cache.clear()  # resends are counted in the cache
        self.addCleanup(cache.clear)  # so other tests do not see these resends

    def test_creating_an_employee_says_where_the_reason_is_when_sending_fails(self):
        self.client.force_login(self.admin)
        data = {"email": "other@acme.test", "full_name": "Other", "role": Role.EMPLOYEE.value}
        with mock.patch(SEND, side_effect=OSError("no server")):
            response = self.client.post(reverse("person_create"), data, follow=True)
        self.assertIn("could not be sent", page_text(response))
        self.assertIn(REASON, page_text(response))

    def test_resending_to_an_employee_says_where_the_reason_is_when_sending_fails(self):
        self.client.force_login(self.admin)
        with mock.patch(SEND, side_effect=OSError("no server")):
            response = self.client.post(reverse("person_resend_invite", args=[self.employee.pk]), follow=True)
        self.assertIn("could not be sent", page_text(response))
        self.assertIn(REASON, page_text(response))

    def test_creating_an_admin_says_where_the_reason_is_when_sending_fails(self):
        self.client.force_login(self.super_admin)
        data = {"email": "boss@acme.test", "full_name": "Boss"}
        with mock.patch(SEND, side_effect=OSError("no server")):
            response = self.client.post(reverse("organization_admin_create", args=[self.org.pk]), data, follow=True)
        self.assertIn("could not be sent", page_text(response))
        self.assertIn(REASON, page_text(response))

    def test_resending_to_an_admin_says_where_the_reason_is_when_sending_fails(self):
        self.client.force_login(self.super_admin)
        with mock.patch(SEND, side_effect=OSError("no server")):
            response = self.client.post(
                reverse("organization_admin_resend_invite", args=[self.pending_admin.pk]), follow=True
            )
        self.assertIn("could not be sent", page_text(response))
        self.assertIn(REASON, page_text(response))

    def test_a_successful_send_does_not_show_the_reason_sentence(self):
        self.client.force_login(self.admin)
        response = self.client.post(reverse("person_resend_invite", args=[self.employee.pk]), follow=True)
        self.assertIn("emailed", page_text(response))
        self.assertNotIn(REASON, page_text(response))

    def test_the_failure_message_never_shows_the_error_text_or_the_code(self):
        self.client.force_login(self.admin)
        with mock.patch(SEND, side_effect=OSError("secret-smtp-detail")):
            response = self.client.post(reverse("person_resend_invite", args=[self.employee.pk]), follow=True)
        self.assertNotIn("secret-smtp-detail", response.content.decode())
