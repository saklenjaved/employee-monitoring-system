"""UX-38 (decision 2026-12-07, option B): Admin accounts are never deleted from the product. Only deactivate and reactivate."""
from django.core.cache import cache
from django.test import TestCase
from django.urls import get_resolver, reverse

from accounts.models import Role, User
from accounts.tests.factories import PASSWORD, make_org, make_user
from audit.models import AuditLog


def _all_route_patterns(patterns, prefix=""):
    for entry in patterns:
        text = prefix + str(entry.pattern)
        if hasattr(entry, "url_patterns"):
            yield from _all_route_patterns(entry.url_patterns, text)
        else:
            yield text


class AdminNeverDeletedTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org A")
        cls.other_org = make_org("Org B")
        cls.super_admin = User.objects.create_superuser(email="super@platform.test", password=PASSWORD, full_name="Super")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.other_admin = make_user("admin@b.test", Role.ADMIN, cls.other_org)
        cls.manager = make_user("mgr@a.test", Role.MANAGER, cls.org)
        cls.employee = make_user("emp@a.test", Role.EMPLOYEE, cls.org)

    def setUp(self):
        cache.clear()

    def _delete_paths(self, pk):
        return [
            f"/platform/organizations/admins/{pk}/delete/",
            f"/platform/organizations/admins/{pk}/",
            f"/platform/organizations/admins/{pk}/remove/",
            f"/platform/organizations/{self.org.pk}/admins/{pk}/delete/",
            f"/workforce/admins/{pk}/delete/",
            f"/admin/accounts/user/{pk}/delete/",
        ]

    def _attempt_every_delete(self, client, pk):
        for path in self._delete_paths(pk):
            for method in ("get", "post", "delete", "put", "patch"):
                response = getattr(client, method)(path, {"confirm": "yes", "post": "yes"} if method == "post" else None)
                self.assertNotEqual(response.status_code, 200, f"{method} {path} answered 200")
                self.assertTrue(User.objects.filter(pk=pk).exists(), f"{method} {path} deleted the Admin")

    def test_no_url_pattern_in_the_project_offers_a_delete_for_accounts_or_admins(self):
        offenders = [
            p for p in _all_route_patterns(get_resolver().url_patterns)
            if any(w in p for w in ("delete", "remove", "purge", "destroy")) and ("admin" in p or "user" in p or "account" in p)
        ]
        # The Django admin site generates its own delete route; it is covered by the permission tests below.
        offenders = [p for p in offenders if not p.startswith("admin/")]
        self.assertEqual(offenders, [])

    def test_every_role_and_anonymous_fails_to_delete_an_admin_by_any_method(self):
        for who in (None, self.super_admin, self.admin, self.other_admin, self.manager, self.employee):
            with self.subTest(who=getattr(who, "email", "anonymous")):
                self.client.logout()
                if who:
                    self.client.force_login(who)
                self._attempt_every_delete(self.client, self.admin.pk)
                self.assertEqual(User.objects.filter(role=Role.ADMIN).count(), 2)

    def test_django_admin_site_refuses_delete_even_for_a_superuser(self):
        self.client.force_login(self.super_admin)
        response = self.client.post(f"/admin/accounts/user/{self.admin.pk}/delete/", {"post": "yes"})
        self.assertEqual(response.status_code, 403)
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists())

    def test_django_admin_bulk_delete_action_does_nothing(self):
        self.client.force_login(self.super_admin)
        self.client.post(
            "/admin/accounts/user/",
            {"action": "delete_selected", "_selected_action": [self.admin.pk], "post": "yes"},
        )
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists())

    # --- deactivate and reactivate still work, audited ------------------------------------------------

    def test_super_admin_deactivates_and_reactivates_with_audit_entries(self):
        self.client.force_login(self.super_admin)
        url = reverse("organization_admin_set_active", args=[self.admin.pk])
        self.client.post(url, {"active": "0"})
        self.admin.refresh_from_db()
        self.assertFalse(self.admin.is_active)
        self.assertEqual(AuditLog.objects.filter(action="user.deactivated", target_id=str(self.admin.pk)).count(), 1)
        self.client.post(url, {"active": "1"})
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)
        self.assertEqual(AuditLog.objects.filter(action="user.activated", target_id=str(self.admin.pk)).count(), 1)
        self.assertFalse(AuditLog.objects.filter(action__icontains="delete").exists())

    def test_deactivating_twice_does_not_write_a_second_audit_entry(self):
        self.client.force_login(self.super_admin)
        url = reverse("organization_admin_set_active", args=[self.admin.pk])
        self.client.post(url, {"active": "0"})
        self.client.post(url, {"active": "0"})
        self.assertEqual(AuditLog.objects.filter(action="user.deactivated", target_id=str(self.admin.pk)).count(), 1)

    def test_deactivate_by_get_changes_nothing(self):
        self.client.force_login(self.super_admin)
        response = self.client.get(reverse("organization_admin_set_active", args=[self.admin.pk]), {"active": "0"})
        self.assertEqual(response.status_code, 405)
        self.admin.refresh_from_db()
        self.assertTrue(self.admin.is_active)

    def test_non_super_admin_roles_and_anonymous_cannot_deactivate_an_admin_of_any_organization(self):
        url_for = lambda target: reverse("organization_admin_set_active", args=[target.pk])
        for who in (None, self.admin, self.other_admin, self.manager, self.employee):
            for target in (self.admin, self.other_admin):
                with self.subTest(who=getattr(who, "email", "anonymous"), target=target.email):
                    self.client.logout()
                    if who:
                        self.client.force_login(who)
                    response = self.client.post(url_for(target), {"active": "0"})
                    self.assertNotEqual(response.status_code, 200)
                    target.refresh_from_db()
                    self.assertTrue(target.is_active)
        self.assertFalse(AuditLog.objects.filter(action="user.deactivated").exists())

    def test_a_non_admin_user_id_is_not_reachable_through_the_admin_deactivate_route(self):
        self.client.force_login(self.super_admin)
        response = self.client.post(reverse("organization_admin_set_active", args=[self.employee.pk]), {"active": "0"})
        self.assertEqual(response.status_code, 404)
        self.employee.refresh_from_db()
        self.assertTrue(self.employee.is_active)

    def test_a_deactivated_admin_cannot_sign_in_and_a_reactivated_one_can(self):
        self.client.force_login(self.super_admin)
        self.client.post(reverse("organization_admin_set_active", args=[self.admin.pk]), {"active": "0"})
        self.client.logout()
        response = self.client.post(reverse("login"), {"username": "admin@a.test", "password": PASSWORD})
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)
        self.assertEqual(self.client.get(reverse("organization_admin_edit", args=[self.admin.pk])).status_code, 302)
        self.client.force_login(self.super_admin)
        self.client.post(reverse("organization_admin_set_active", args=[self.admin.pk]), {"active": "1"})
        self.client.logout()
        self.client.post(reverse("login"), {"username": "admin@a.test", "password": PASSWORD})
        self.assertEqual(self.client.session.get("_auth_user_id"), str(self.admin.pk))

    # --- no Delete on the pages ---------------------------------------------------------------------

    def test_admins_list_and_organization_page_show_no_delete_text_or_url(self):
        self.client.force_login(self.super_admin)
        for url in (reverse("admin_list"), reverse("organization_detail", args=[self.org.pk])):
            with self.subTest(url=url):
                html = self.client.get(url).content.decode()
                self.assertIn(self.admin.email if "admins" in url else "Deactivate", html)
                self.assertNotIn("delete", html.lower())
                self.assertNotIn("/remove", html.lower())

    def test_admins_list_has_no_state_changing_form_so_nothing_can_be_deleted_from_it(self):
        self.client.force_login(self.super_admin)
        html = self.client.get(reverse("admin_list")).content.decode()
        import re

        form_targets = re.findall(r'<form[^>]*action="([^"]*)"', html)
        self.assertEqual([t for t in form_targets if "/admins/" in t], [])

    def test_the_user_model_admin_has_delete_switched_off(self):
        from django.contrib import admin as django_admin

        user_admin = django_admin.site._registry[User]
        self.assertFalse(user_admin.has_delete_permission(None))
