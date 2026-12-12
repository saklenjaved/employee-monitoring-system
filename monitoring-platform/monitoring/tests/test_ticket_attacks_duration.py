"""Adversarial tests for A4: the monitoring duration moved to Monitoring settings."""
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from audit.models import AuditLog
from monitoring.models import MonitoringPolicy
from screenshots.models import ScreenshotPolicy
from screenshots.services import monitoring_seconds

MONITORING = {
    "enabled": "on",
    "days": ["0", "1"],
    "start_time": "09:00",
    "end_time": "17:00",
    "sample_interval_seconds": "20",
    "idle_threshold_seconds": "600",
    "sync_interval_seconds": "90",
    "timezone": "Asia/Kolkata",
    "monitoring_minutes": "60",
}
SCREENSHOTS = {
    "enabled": "on",
    "interval_seconds": "600",
    "retention_days": "30",
    "blur_level": "none",
    "managers_can_view": "on",
}


class DurationTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org, cls.other_org = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.manager = make_user("m@a.test", Role.MANAGER, cls.org)

    def setUp(self):
        cache.clear()
        self.client.force_login(self.admin)

    def save_monitoring(self, **changes):
        return self.client.post(reverse("policy_settings"), {**MONITORING, **changes})

    def screenshot_policy(self):
        return ScreenshotPolicy.objects.get(organization=self.org)

    def saved_screenshot_policy(self, **values):
        defaults = dict(
            enabled=True, interval_seconds=600, retention_days=30, blur_level="none", managers_can_view=False,
            managers_can_download=False, monitoring_minutes=120,
        )
        return ScreenshotPolicy.objects.create(organization=self.org, **{**defaults, **values})

    def screenshot_values(self):
        policy = self.screenshot_policy()
        return (policy.enabled, policy.interval_seconds, policy.retention_days, policy.blur_level,
                policy.managers_can_view, policy.managers_can_download)

    def test_saving_monitoring_settings_keeps_every_screenshot_value(self):
        self.saved_screenshot_policy()
        self.save_monitoring(enabled="")
        self.assertEqual(self.screenshot_values(), (True, 600, 30, "none", False, False))
        self.assertEqual(monitoring_seconds(self.org), 3600)

    def test_saving_screenshot_settings_keeps_the_duration_and_ignores_a_forged_one(self):
        self.saved_screenshot_policy()
        response = self.client.post(reverse("screenshot_settings"), {**SCREENSHOTS, "monitoring_minutes": "15"})
        self.assertEqual(response.status_code, 302)
        self.assertTrue(self.screenshot_policy().managers_can_view)
        self.assertEqual(self.screenshot_policy().monitoring_minutes, 120)

    def test_screenshot_settings_page_no_longer_shows_the_field(self):
        self.assertNotContains(self.client.get(reverse("screenshot_settings")), "monitoring_minutes")

    def test_monitoring_page_shows_the_saved_duration(self):
        self.saved_screenshot_policy()
        response = self.client.get(reverse("policy_settings"))
        self.assertContains(response, 'name="monitoring_minutes" value="120"')

    def test_values_outside_the_range_save_neither_policy(self):
        self.saved_screenshot_policy()
        for value in ("14", "1441", "0", "-60", "", "abc", "60.5"):
            with self.subTest(value=value):
                response = self.save_monitoring(monitoring_minutes=value)
                self.assertIn("monitoring_minutes", response.context["form"].errors)
        self.assertEqual(self.screenshot_policy().monitoring_minutes, 120)
        self.assertFalse(MonitoringPolicy.objects.filter(organization=self.org, sample_interval_seconds=20).exists())
        self.assertFalse(AuditLog.objects.filter(action__endswith="_policy.changed").exists())

    def test_exact_edges_are_accepted(self):
        for value, seconds in (("15", 900), ("1440", 86400)):
            self.save_monitoring(monitoring_minutes=value)
            self.assertEqual(monitoring_seconds(self.org), seconds)

    def test_changing_only_the_duration_is_audited_once(self):
        self.save_monitoring()
        before = set(AuditLog.objects.values_list("pk", flat=True))
        self.save_monitoring(monitoring_minutes="90")
        entry = AuditLog.objects.exclude(pk__in=before).get()
        self.assertEqual((entry.actor, entry.organization), (self.admin, self.org))
        self.assertIn("monitoring_minutes: 60->90", entry.detail)

    def test_a_failed_duration_save_leaves_the_monitoring_policy_unchanged(self):
        with patch("screenshots.services.record_event", side_effect=RuntimeError("db down")):
            with self.assertRaises(RuntimeError):
                self.save_monitoring()
        self.assertFalse(MonitoringPolicy.objects.filter(organization=self.org, sample_interval_seconds=20).exists())
        self.assertFalse(AuditLog.objects.filter(action__endswith="_policy.changed").exists())

    def test_another_organization_is_not_touched_by_a_forged_organization_id(self):
        self.save_monitoring(organization=str(self.other_org.pk), organization_id=str(self.other_org.pk))
        self.assertFalse(ScreenshotPolicy.objects.filter(organization=self.other_org).exists())
        self.assertEqual(monitoring_seconds(self.other_org), 480 * 60)

    def test_manager_cannot_change_the_duration(self):
        self.client.force_login(self.manager)
        self.assertEqual(self.save_monitoring().status_code, 403)
        self.assertEqual(monitoring_seconds(self.org), 480 * 60)
