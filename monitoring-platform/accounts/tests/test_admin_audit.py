"""Changes made in the Django admin site must be audited, and nothing can be deleted there."""

from django.contrib.admin.sites import site
from django.test import RequestFactory, TestCase

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_super_admin, make_user
from audit.models import AuditLog
from organizations.models import Organization


class FakeForm:
    changed_data = ["role", "organization"]


class AdminSiteAuditTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org")
        cls.super_admin = make_super_admin()
        cls.employee = make_user("e@org.test", Role.EMPLOYEE, cls.org)

    def request(self):
        request = RequestFactory().post("/admin/")
        request.user = self.super_admin
        return request

    def test_changing_a_user_in_the_admin_is_audited(self):
        model_admin = site._registry[User]
        self.employee.role = Role.MANAGER
        model_admin.save_model(self.request(), self.employee, FakeForm(), change=True)
        entry = AuditLog.objects.get(action="user.changed_in_admin")
        self.assertEqual(entry.actor, self.super_admin)
        self.assertEqual(entry.target_id, str(self.employee.pk))
        self.assertEqual(entry.organization, self.org)
        self.assertEqual(entry.detail, "fields: organization, role")

    def test_changing_an_organization_in_the_admin_is_audited(self):
        model_admin = site._registry[Organization]
        self.org.is_active = False

        class Form:
            changed_data = ["is_active"]

        model_admin.save_model(self.request(), self.org, Form(), change=True)
        self.assertTrue(AuditLog.objects.filter(action="organization.changed_in_admin", organization=self.org).exists())

    def test_users_and_organizations_cannot_be_deleted_in_the_admin(self):
        for model in (User, Organization):
            self.assertFalse(site._registry[model].has_delete_permission(self.request()))
