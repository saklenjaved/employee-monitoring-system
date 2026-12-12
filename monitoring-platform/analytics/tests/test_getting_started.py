"""A1: the Getting started checklist."""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics.getting_started import checklist
from analytics.models import ActivityDaily
from devices.models import Device
from monitoring.models import MonitoringPolicy
from screenshots.models import ScreenshotPolicy

URL = "dashboard_organization"


class GettingStartedTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org, cls.other_org = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)

    def setUp(self):
        self.client.force_login(self.admin)

    def done(self):
        self.org.refresh_from_db()
        return [step["done"] for step in checklist(self.org)["steps"]]

    def employee(self, org=None, email="e@a.test"):
        return make_user(email, Role.EMPLOYEE, org or self.org)

    def device(self, user):
        return Device.objects.create(
            organization=user.organization,
            user=user,
            name="PC",
            os_version="Windows 11",
            agent_version="0.1.0",
            credential_hash=f"hash-{user.pk}",
            credential_expires_at=timezone.now() + timedelta(days=30),
        )

    def test_a_new_organization_sees_five_open_steps_and_no_all_clear(self):
        page = self.client.get(reverse(URL))
        self.assertContains(page, "Getting started")
        self.assertContains(page, "0 of 5 steps done")
        self.assertNotContains(page, "running smoothly")
        self.assertNotContains(page, "All clear")

    def test_viewing_the_settings_pages_ticks_nothing(self):
        self.client.get(reverse("policy_settings"))
        self.client.get(reverse("screenshot_settings"))
        self.assertEqual(self.done(), [False] * 5)

    def test_saving_unchanged_monitoring_settings_ticks_step_one_without_a_new_version(self):
        self.client.get(reverse("policy_settings"))
        policy = MonitoringPolicy.objects.get(organization=self.org)
        response = self.client.post(
            reverse("policy_settings"),
            {
                "enabled": "on",
                "days": [str(day) for day in policy.days],
                "start_time": "09:00",
                "end_time": "18:00",
                "sample_interval_seconds": 30,
                "idle_threshold_seconds": 300,
                "sync_interval_seconds": 60,
                "monitoring_minutes": 480,
                "timezone": policy.timezone,
            },
        )
        self.assertEqual(response.status_code, 302)
        after = MonitoringPolicy.objects.get(organization=self.org)
        self.assertEqual((after.reviewed, after.version), (True, policy.version))
        self.assertEqual(self.done(), [True, False, False, False, False])

    def test_saving_screenshots_off_ticks_step_three(self):
        response = self.client.post(reverse("screenshot_settings"), {"monitoring_minutes": 480})
        self.assertEqual(response.status_code, 302, getattr(response, "context", None) and response.context["form"].errors)
        self.assertFalse(ScreenshotPolicy.objects.get(organization=self.org).enabled)
        self.assertEqual(self.done(), [False, False, True, False, False])

    def test_people_and_pcs_tick_their_own_steps_and_other_organizations_do_not(self):
        self.device(self.employee(self.other_org, "e@b.test"))
        self.assertEqual(self.done(), [False] * 5)
        self.device(self.employee())
        self.assertEqual(self.done(), [False, True, False, True, False])

    def test_the_list_goes_away_once_activity_has_arrived(self):
        ActivityDaily.objects.create(organization=self.org, user=self.employee(), date=timezone.localdate())
        self.assertNotContains(self.client.get(reverse(URL)), "Getting started")

    def test_hiding_it_is_per_organization(self):
        self.assertEqual(self.client.get(reverse("hide_getting_started")).status_code, 405)
        self.client.post(reverse("hide_getting_started"))
        self.assertNotContains(self.client.get(reverse(URL)), "steps done")
        self.other_org.refresh_from_db()
        self.assertFalse(self.other_org.setup_checklist_hidden)

    def test_other_roles_neither_see_nor_hide_it(self):
        for role, email in ((Role.MANAGER, "m@a.test"), (Role.EMPLOYEE, "x@a.test")):
            self.client.force_login(make_user(email, role, self.org))
            self.assertNotContains(self.client.get(reverse("dashboard"), follow=True), "Getting started")
            self.assertEqual(self.client.post(reverse("hide_getting_started")).status_code, 403)
