"""UX-70: an Admin sees a Super Admin's name only, never the email (page, search, CSV). The Super Admin sees all."""
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_super_admin, make_user
from audit.services import record_event

SECRET = "root-secret@platform.test"


class SuperAdminEmailHiddenTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org A")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.super_admin = make_super_admin(SECRET)
        cls.super_admin.full_name = "Priya Platform"
        cls.super_admin.save()
        record_event(cls.super_admin, "organization.created", organization=cls.org, target=cls.org)
        record_event(cls.admin, "user.name_changed", organization=cls.org, detail="x")

    def get(self, path, query="", user=None):
        self.client.force_login(user or self.admin)
        return self.client.get(f"{reverse(path)}?{query}")

    def test_admin_page_shows_the_name_and_not_the_email(self):
        response = self.get("audit_log_list")
        self.assertContains(response, "Priya Platform")
        self.assertNotContains(response, SECRET)
        self.assertContains(response, "admin@a.test")  # their own organization's emails stay

    def test_admin_cannot_find_a_super_admin_by_email_search(self):
        for query in ("q=root-secret", f"q={SECRET}"):
            response = self.get("audit_log_list", query)
            self.assertEqual(list(response.context["listing"]["page"]), [])

    def test_admin_can_search_a_super_admin_by_name(self):
        response = self.get("audit_log_list", "q=Priya")
        self.assertEqual([e.action for e in response.context["listing"]["page"]], ["organization.created"])

    def test_admin_csv_has_the_name_and_no_email(self):
        body = self.get("audit_log_export").content.decode()
        self.assertIn("Priya Platform", body)
        self.assertNotIn(SECRET, body)

    def test_a_nameless_super_admin_shows_a_generic_label(self):
        self.super_admin.full_name = ""
        self.super_admin.save()
        response = self.get("audit_log_list")
        self.assertContains(response, "Platform administrator")
        self.assertNotContains(response, SECRET)

    def test_the_super_admin_still_sees_the_email_and_can_search_it(self):
        response = self.get("audit_log_list", "q=root-secret", user=self.super_admin)
        self.assertContains(response, SECRET)
        self.assertEqual(len(response.context["listing"]["page"]), 1)
        self.assertIn(SECRET, self.get("audit_log_export", user=self.super_admin).content.decode())

    def test_the_entry_keeps_the_user_id_and_email(self):
        from audit.models import AuditLog

        entry = AuditLog.objects.get(action="organization.created")
        self.assertEqual(entry.actor_id, self.super_admin.pk)
        self.assertEqual(entry.actor_email, SECRET)


class DeletedAccountTests(TestCase):
    """An entry whose account was deleted has no known role, so an Admin sees a generic label."""

    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org A")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.super_admin = make_super_admin(SECRET)
        record_event(cls.super_admin, "organization.created", organization=cls.org, target=cls.org)
        record_event(None, "monitoring.started", organization=cls.org, detail="by the system")
        from accounts.models import User

        User.objects.filter(pk=cls.super_admin.pk).delete()

    def get(self, path, query="", user=None):
        self.client.force_login(user or self.admin)
        return self.client.get(f"{reverse(path)}?{query}")

    def test_admin_sees_former_user_not_the_email_on_page_and_csv(self):
        response = self.get("audit_log_list")
        self.assertContains(response, "Former user")
        self.assertContains(response, "System")
        self.assertNotContains(response, SECRET)
        body = self.get("audit_log_export").content.decode()
        self.assertIn("Former user", body)
        self.assertNotIn(SECRET, body)

    def test_admin_cannot_find_the_deleted_account_by_email_or_sort_on_it(self):
        self.assertEqual(list(self.get("audit_log_list", "q=root-secret").context["listing"]["page"]), [])
        self.assertNotContains(self.get("audit_log_list", "sort=who&dir=asc"), SECRET)

    def test_the_super_admin_still_sees_the_stored_email(self):
        other = make_super_admin("other@platform.test")
        self.assertContains(self.get("audit_log_list", user=other), SECRET)
