"""Attacks on A6: the New person copy, and a double submit that must be a form error and not a 500."""
import re
from unittest.mock import patch

from django.core import mail
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from accounts.models import Membership, Role, User
from accounts.tests.factories import make_org, make_user
from audit.models import AuditLog
from workforce import services
from workforce.models import EmployeeProfile


class PersonCreateTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org A")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)

    def setUp(self):
        cache.clear()
        self.client.force_login(self.admin)

    def form(self, **changes):
        data = {"email": "new@a.test", "full_name": "New Person", "role": Role.EMPLOYEE, "employee_code": "E1"}
        data.update(changes)
        return data

    def submit_while_a_first_submit_wins(self, **second):
        """The second request passed its form checks, then the first one saved before it did."""
        real = services.create_person

        def first_then_second(*args, **kwargs):
            real(*args, **kwargs)
            changed = list(args)
            changed[3] = second.get("full_name", args[3])
            changed[5] = second.get("employee_code", args[5])
            return real(*changed, **kwargs)

        with patch("workforce.views.services.create_person", side_effect=first_then_second):
            return self.client.post(reverse("person_create"), self.form())

    def test_a_double_submit_shows_a_form_error_and_not_a_server_error(self):
        response = self.submit_while_a_first_submit_wins()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            list(response.context["form"].non_field_errors()),
            ["This person already has an open invitation or membership in your organization."],
        )
        self.assertNotContains(response, "Traceback")

    def test_a_double_submit_creates_one_invitation_one_audit_entry_and_one_email(self):
        self.submit_while_a_first_submit_wins(full_name="Changed Name", employee_code="E2")
        person = User.objects.get(email="new@a.test")
        self.assertEqual(person.full_name, "New Person")
        self.assertEqual(Membership.objects.filter(user=person).count(), 1)
        self.assertEqual(EmployeeProfile.objects.get(user=person).employee_code, "E1")
        self.assertEqual(AuditLog.objects.filter(action="membership.invited").count(), 1)
        self.assertEqual([m.to for m in mail.outbox], [["new@a.test"]])

    def test_posting_the_same_form_again_later_is_a_form_error(self):
        self.client.post(reverse("person_create"), self.form())
        response = self.client.post(reverse("person_create"), self.form(email="NEW@A.TEST"))
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.context["form"].errors)
        self.assertEqual(User.objects.filter(email="new@a.test").count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_the_page_promises_the_activation_code_the_email_really_holds(self):
        page = self.client.get(reverse("person_create"))
        self.assertContains(page, "8-digit activation code")
        self.assertNotContains(page, "link to choose a password")
        self.client.post(reverse("person_create"), self.form())
        self.assertRegex(mail.outbox[0].body, re.compile(r"(?<!\d)\d{8}(?!\d)"))
