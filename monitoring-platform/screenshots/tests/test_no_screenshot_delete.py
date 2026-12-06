"""UX-61 (owner decision 2026-12-07, option B): no role deletes a screenshot from the web.

Only the retention command removes screenshots. View and download stay audited.
These tests are written from the ticket, not from the code.
"""
from datetime import timedelta
from io import StringIO
from pathlib import Path

from django.conf import settings
from django.contrib import admin
from django.core.management import call_command
from django.test import RequestFactory, TestCase
from django.urls import URLPattern, URLResolver, get_resolver, reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics.tests.helpers import make_device
from audit.models import AuditLog
from screenshots import services
from screenshots.models import Screenshot, ScreenshotStatus
from screenshots.tests.fakes import FakeStorage
from screenshots.tests.test_cleanup_and_storage import NOW
from screenshots.tests.test_pages import ScreenshotPageTestCase, make_shot

WORDS = ("delete", "destroy", "remove", "purge", "discard", "erase", "trash")
METHODS = ("get", "post", "put", "patch", "delete")


def all_patterns(resolver=None, prefix=""):
    """Every (full route, name, callback) in the project's URL configuration."""
    resolver = resolver or get_resolver()
    for entry in resolver.url_patterns:
        route = prefix + str(entry.pattern)
        if isinstance(entry, URLResolver):
            yield from all_patterns(entry, route)
        elif isinstance(entry, URLPattern):
            yield route, entry.name or "", entry.callback


class NoDeleteRouteTests(ScreenshotPageTestCase):
    def test_no_url_in_the_project_offers_a_screenshot_delete(self):
        # Exclusion removal is a different feature (it removes a rule, not an image).
        offenders = []
        for route, name, callback in all_patterns():
            text = f"{route} {name} {callback.__module__}.{callback.__name__}".lower()
            if "screenshot" not in text:
                continue
            if "exclusion" in text:
                continue
            if any(word in text for word in WORDS):
                offenders.append(route)
        self.assertEqual(offenders, [])

    def test_every_screenshot_route_is_view_only_or_settings(self):
        names = {name for route, name, cb in all_patterns() if route.startswith("screenshots/")}
        self.assertEqual(
            names,
            {
                "screenshot_list",
                "screenshot_settings",
                "screenshot_exclusions",
                "screenshot_exclusion_remove",
                "screenshot_detail",
                "screenshot_image",
                "screenshot_download",
            },
        )

    def test_removed_functions_are_gone_from_the_services_and_views(self):
        from screenshots import views

        for name in ("delete_screenshot", "can_delete"):
            self.assertFalse(hasattr(services, name), name)
        self.assertFalse(hasattr(views, "screenshot_delete"))

    def test_no_application_file_still_mentions_the_removed_delete(self):
        base = Path(settings.BASE_DIR)
        leftovers = []
        for folder in ("screenshots", "templates", "static"):
            for path in (base / folder).rglob("*"):
                if not path.is_file() or path.suffix not in {".py", ".html", ".js", ".css"}:
                    continue
                if "tests" in path.parts or "__pycache__" in path.parts or path.name == "test_pages.py":
                    continue
                text = path.read_text(encoding="utf-8", errors="ignore")
                for needle in ("screenshot_delete", "delete_screenshot", "screenshot.deleted", "can_delete"):
                    if needle in text:
                        leftovers.append(f"{path.name}: {needle}")
        self.assertEqual(leftovers, [])


class EveryRoleCannotDeleteTests(ScreenshotPageTestCase):
    def candidate_paths(self, shot):
        pk = shot.pk
        return [
            f"/screenshots/{pk}/delete/",
            f"/screenshots/{pk}/remove/",
            f"/screenshots/{pk}/destroy/",
            f"/screenshots/{pk}/image/delete/",
            f"/screenshots/{pk}/image/",
            f"/screenshots/{pk}/download/",
            f"/screenshots/{pk}/",
            f"/screenshots/delete/{pk}/",
            "/screenshots/delete/",
            "/screenshots/bulk-delete/",
            "/screenshots/",
        ]

    def users(self):
        return [None, self.super_admin, self.admin_a, self.admin_b, self.manager1, self.e1]

    def test_no_role_and_no_method_removes_a_screenshot_record_or_image(self):
        services.update_policy(self.admin_a, self.org_a, {"managers_can_view": True, "managers_can_download": True})
        before = set(Screenshot.objects.values_list("pk", flat=True))
        for user in self.users():
            for method in METHODS:
                for path in self.candidate_paths(self.shot1):
                    self.client.logout()
                    if user:
                        self.client.force_login(user)
                    getattr(self.client, method)(path, {"delete": "1", "action": "delete", "ids": [self.shot1.pk]})
        self.assertEqual(set(Screenshot.objects.values_list("pk", flat=True)), before)
        self.assertEqual(FakeStorage.deleted, [])
        self.assertFalse(AuditLog.objects.filter(action__icontains="delet").exists())

    def test_dedicated_delete_paths_never_answer_success_to_anyone(self):
        dedicated = ("delete/", "remove/", "destroy/")
        for user in self.users():
            for method in METHODS:
                for tail in dedicated:
                    self.client.logout()
                    if user:
                        self.client.force_login(user)
                    response = getattr(self.client, method)(f"/screenshots/{self.shot1.pk}/{tail}")
                    self.assertIn(
                        response.status_code,
                        (302, 403, 404, 405),
                        f"{getattr(user, 'email', 'anonymous')} {method} {tail} -> {response.status_code}",
                    )
                    if response.status_code == 302:  # only the sign-in redirect is allowed
                        self.assertIn("login", response["Location"].lower() + "sign")  # sign-in page
                        self.assertNotIn("/screenshots/", response["Location"].split("?")[0])

    def test_other_organization_screenshot_stays_unreachable_and_undeleted(self):
        self.client.force_login(self.admin_a)
        for suffix in ("", "image/", "download/", "delete/"):
            for method in ("get", "post", "delete"):
                response = getattr(self.client, method)(f"/screenshots/{self.shot_b.pk}/{suffix}")
                self.assertEqual(response.status_code, 404, f"{method} {suffix}")
        self.assertTrue(Screenshot.objects.filter(pk=self.shot_b.pk).exists())
        self.assertFalse(AuditLog.objects.filter(organization=self.org_b, action__startswith="screenshot.").exists())


class NoDeleteControlTests(ScreenshotPageTestCase):
    def pages(self):
        return [
            reverse("screenshot_detail", args=[self.shot1.pk]),
            reverse("screenshot_detail", args=[self.failed.pk]),
            reverse("screenshot_detail", args=[self.pending.pk]),
            reverse("screenshot_list"),
            reverse("screenshot_settings"),
        ]

    def test_no_page_shows_a_delete_control_or_browser_confirm(self):
        services.update_policy(self.admin_a, self.org_a, {"managers_can_view": True, "managers_can_download": True})
        for user in (self.admin_a, self.manager1):
            self.client.force_login(user)
            for url in self.pages():
                response = self.client.get(url)
                if response.status_code != 200:  # a Manager has no settings page
                    continue
                html = response.content.decode().lower()
                with self.subTest(user=user.email, url=url):
                    self.assertNotIn("confirm(", html)
                    self.assertNotIn("delete screenshot", html)
                    self.assertNotIn("/delete/", html)
                    self.assertNotRegex(html, r"<button[^>]*>\s*delete")

    def test_detail_page_has_no_form_that_posts_to_a_screenshot(self):
        self.client.force_login(self.admin_a)
        html = self.client.get(reverse("screenshot_detail", args=[self.shot1.pk])).content.decode().lower()
        self.assertNotIn('method="post"', html.split("<main")[-1])


class DjangoAdminTests(ScreenshotPageTestCase):
    def test_django_admin_does_not_let_anyone_delete_a_screenshot(self):
        root = make_user("root@a.test", Role.ADMIN, self.org_a)
        root.is_staff = True
        root.is_superuser = True
        root.save()
        self.client.force_login(root)
        registered = admin.site._registry.get(Screenshot)
        if registered is not None:
            request = RequestFactory().get("/")
            request.user = root
            self.assertFalse(registered.has_delete_permission(request, self.shot1))
            self.assertNotIn("delete_selected", registered.get_actions(request))
        path = f"/admin/screenshots/screenshot/{self.shot1.pk}/delete/"
        self.client.get(path)
        self.client.post(path, {"post": "yes"})
        self.client.post(
            "/admin/screenshots/screenshot/",
            {"action": "delete_selected", "_selected_action": [self.shot1.pk], "post": "yes"},
        )
        self.assertTrue(Screenshot.objects.filter(pk=self.shot1.pk).exists())


class ViewAndDownloadAuditTests(ScreenshotPageTestCase):
    def setUp(self):
        super().setUp()
        services.update_policy(self.admin_a, self.org_a, {"managers_can_view": True, "managers_can_download": True})

    def count(self, action):
        return AuditLog.objects.filter(action=action).count()

    def test_admin_view_and_download_each_write_exactly_one_entry(self):
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("screenshot_image", args=[self.shot2.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertEqual((self.count("screenshot.viewed"), self.count("screenshot.downloaded")), (1, 0))
        response = self.client.get(reverse("screenshot_download", args=[self.shot2.pk]))
        self.assertEqual(response.status_code, 302)
        self.assertIn("download=screenshot-", response["Location"])
        self.assertEqual((self.count("screenshot.viewed"), self.count("screenshot.downloaded")), (1, 1))
        entry = AuditLog.objects.get(action="screenshot.viewed")
        self.assertEqual((entry.actor_id, entry.organization_id, entry.target_id), (self.admin_a.pk, self.org_a.pk, str(self.shot2.pk)))

    def test_manager_of_the_team_view_and_download_write_one_entry_each(self):
        self.client.force_login(self.manager1)
        self.assertEqual(self.client.get(reverse("screenshot_image", args=[self.shot1.pk])).status_code, 302)
        self.assertEqual(self.client.get(reverse("screenshot_download", args=[self.shot1.pk])).status_code, 302)
        self.assertEqual((self.count("screenshot.viewed"), self.count("screenshot.downloaded")), (1, 1))
        self.assertEqual(AuditLog.objects.get(action="screenshot.viewed").actor_id, self.manager1.pk)

    def test_denied_roles_write_no_entry_and_get_no_link(self):
        cases = (
            (None, self.shot1, (302,)),
            (self.e1, self.shot1, (403, 404)),
            (self.super_admin, self.shot1, (403, 404)),
            (self.admin_b, self.shot1, (404,)),
            (self.manager2, self.shot1, (404,)),  # a Manager of another team
            (self.admin_a, self.shot_b, (404,)),  # another organization's screenshot
        )
        for user, shot, allowed in cases:
            for name in ("screenshot_image", "screenshot_download"):
                self.client.logout()
                if user:
                    self.client.force_login(user)
                response = self.client.get(reverse(name, args=[shot.pk]))
                label = f"{getattr(user, 'email', 'anonymous')} {name}"
                self.assertIn(response.status_code, allowed, label)
                if response.status_code == 302:
                    self.assertNotIn("storage.test", response["Location"], label)
        self.assertEqual(AuditLog.objects.filter(action__in=("screenshot.viewed", "screenshot.downloaded")).count(), 0)

    def test_manager_without_download_permission_can_view_but_not_download(self):
        services.update_policy(self.admin_a, self.org_a, {"managers_can_download": False})
        self.client.force_login(self.manager1)
        self.assertEqual(self.client.get(reverse("screenshot_download", args=[self.shot1.pk])).status_code, 404)
        self.assertEqual(self.count("screenshot.downloaded"), 0)
        self.assertEqual(self.client.get(reverse("screenshot_image", args=[self.shot1.pk])).status_code, 302)
        self.assertEqual(self.count("screenshot.viewed"), 1)

    def test_a_screenshot_without_an_image_gives_no_link_and_no_entry(self):
        self.client.force_login(self.admin_a)
        for shot in (self.failed, self.pending):
            self.assertEqual(self.client.get(reverse("screenshot_image", args=[shot.pk])).status_code, 404)
            self.assertEqual(self.client.get(reverse("screenshot_download", args=[shot.pk])).status_code, 404)
        self.assertEqual(AuditLog.objects.filter(action__in=("screenshot.viewed", "screenshot.downloaded")).count(), 0)

    def test_opening_the_detail_page_does_not_change_or_audit_anything(self):
        self.client.force_login(self.admin_a)
        before = AuditLog.objects.count()
        self.assertEqual(self.client.get(reverse("screenshot_detail", args=[self.shot2.pk])).status_code, 200)
        self.assertEqual(AuditLog.objects.count(), before)


class RetentionIsTheOnlyRemovalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a, cls.org_b, cls.org_c = make_org("A"), make_org("B"), make_org("C")
        cls.admin_a = make_user("admin@a.test", Role.ADMIN, cls.org_a)
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.org_b)
        cls.e_a = make_user("e@a.test", Role.EMPLOYEE, cls.org_a)
        cls.e_b = make_user("e@b.test", Role.EMPLOYEE, cls.org_b)
        cls.e_c = make_user("e@c.test", Role.EMPLOYEE, cls.org_c)
        cls.d_a, cls.d_b, cls.d_c = make_device(cls.e_a), make_device(cls.e_b), make_device(cls.e_c)
        base = {"interval_seconds": 600, "blur_level": "low"}
        services.update_policy(cls.admin_a, cls.org_a, {**base, "retention_days": 30})
        services.update_policy(cls.admin_b, cls.org_b, {**base, "retention_days": 7})
        # Organization C has no retention period.

    def setUp(self):
        FakeStorage.reset()

    def test_the_command_removes_only_expired_screenshots_and_their_images(self):
        old_a = make_shot(self.e_a, self.d_a, NOW - timedelta(days=31))
        edge_a = make_shot(self.e_a, self.d_a, NOW - timedelta(days=30))  # exactly at the limit: kept
        fresh_a = make_shot(self.e_a, self.d_a, NOW - timedelta(days=1))
        old_b = make_shot(self.e_b, self.d_b, NOW - timedelta(days=8))
        fresh_b = make_shot(self.e_b, self.d_b, NOW - timedelta(days=6))
        keep_c = make_shot(self.e_c, self.d_c, NOW - timedelta(days=4000))
        self.assertEqual(services.delete_expired(NOW), 2)
        self.assertEqual(
            set(Screenshot.objects.values_list("pk", flat=True)), {edge_a.pk, fresh_a.pk, fresh_b.pk, keep_c.pk}
        )
        self.assertEqual(set(FakeStorage.deleted), {old_a.object_key, old_b.object_key})
        entries = AuditLog.objects.filter(action="screenshot.retention_deleted")
        self.assertEqual(sorted(entries.values_list("organization_id", flat=True)), sorted([self.org_a.pk, self.org_b.pk]))
        self.assertFalse(entries.filter(organization=self.org_c).exists())
        self.assertFalse(entries.filter(actor__isnull=False).exists())  # a system action, not a person

    def test_one_organization_never_loses_screenshots_to_anothers_period(self):
        # 10 days old: expired for B (7 days) but inside A's 30 days.
        shot_a = make_shot(self.e_a, self.d_a, NOW - timedelta(days=10))
        shot_b = make_shot(self.e_b, self.d_b, NOW - timedelta(days=10))
        services.delete_expired(NOW)
        self.assertTrue(Screenshot.objects.filter(pk=shot_a.pk).exists())
        self.assertFalse(Screenshot.objects.filter(pk=shot_b.pk).exists())
        self.assertEqual(FakeStorage.deleted, [shot_b.object_key])

    def test_nothing_is_removed_when_no_organization_has_a_period(self):
        from screenshots.models import ScreenshotPolicy

        ScreenshotPolicy.objects.update(retention_days=None)
        shot = make_shot(self.e_a, self.d_a, NOW - timedelta(days=9000))
        self.assertEqual(services.delete_expired(NOW), 0)
        self.assertTrue(Screenshot.objects.filter(pk=shot.pk).exists())
        self.assertEqual(FakeStorage.deleted, [])
        self.assertFalse(AuditLog.objects.filter(action="screenshot.retention_deleted").exists())

    def test_the_management_command_still_runs_the_retention_delete(self):
        old_b = make_shot(self.e_b, self.d_b, NOW - timedelta(days=8))
        # captured long before the real "now", so it is expired for any retention period set here
        out = StringIO()
        call_command("cleanup_screenshots", stdout=out)
        self.assertFalse(Screenshot.objects.filter(pk=old_b.pk).exists())
        self.assertIn("Deleted 1 expired screenshot", out.getvalue())
        self.assertEqual(AuditLog.objects.filter(action="screenshot.retention_deleted").count(), 1)

    def test_an_expired_screenshot_is_gone_from_the_web_afterwards(self):
        old_a = make_shot(self.e_a, self.d_a, NOW - timedelta(days=31))
        services.delete_expired(NOW)
        self.client.force_login(self.admin_a)
        self.assertEqual(self.client.get(reverse("screenshot_detail", args=[old_a.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("screenshot_image", args=[old_a.pk])).status_code, 404)
