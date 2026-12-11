"""A1 attacks: only Admins, only real data of their own organization, and no false "all is well"."""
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

DASHBOARD = "dashboard_organization"


class GettingStartedAttackTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org, cls.other_org = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.manager = make_user("m@a.test", Role.MANAGER, cls.org)

    def setUp(self):
        self.client.force_login(self.admin)

    def done(self, org=None):
        org = org or self.org
        org.refresh_from_db()
        return [step["done"] for step in checklist(org)["steps"]]

    def device(self, user, **values):
        return Device.objects.create(
            organization=user.organization,
            user=user,
            name="PC",
            os_version="Windows 11",
            agent_version="0.1.0",
            credential_hash=f"hash-{user.pk}",
            credential_expires_at=timezone.now() + timedelta(days=30),
            **values,
        )

    def test_an_invalid_monitoring_save_ticks_nothing(self):
        self.client.get(reverse("policy_settings"))
        response = self.client.post(reverse("policy_settings"), {"timezone": "Mars/Base", "start_time": "x"})
        self.assertEqual(response.status_code, 200)
        self.assertFalse(MonitoringPolicy.objects.get(organization=self.org).reviewed)

    def test_an_invalid_screenshot_save_ticks_nothing(self):
        self.client.post(reverse("screenshot_settings"), {"enabled": "on", "monitoring_minutes": 480})
        self.assertFalse(ScreenshotPolicy.objects.filter(organization=self.org, reviewed=True).exists())

    def test_a_first_ever_screenshot_save_without_visiting_the_page_ticks_the_step(self):
        self.client.post(reverse("screenshot_settings"), {"monitoring_minutes": 480})
        self.assertTrue(self.done()[2])
        self.assertFalse(self.done(self.other_org)[2])

    def test_a_revoked_pc_does_not_tick_install(self):
        employee = make_user("e@a.test", Role.EMPLOYEE, self.org)
        self.device(employee, is_active=False)
        self.assertFalse(self.done()[3])

    def test_another_organizations_activity_does_not_remove_my_list(self):
        other = make_user("e@b.test", Role.EMPLOYEE, self.other_org)
        ActivityDaily.objects.create(organization=self.other_org, user=other, date=timezone.localdate())
        self.assertContains(self.client.get(reverse(DASHBOARD)), "Getting started")

    def test_hide_ignores_an_organization_id_from_the_client(self):
        self.client.post(
            reverse("hide_getting_started") + f"?organization_id={self.other_org.pk}",
            {"organization_id": self.other_org.pk},
        )
        self.other_org.refresh_from_db()
        self.assertFalse(self.other_org.setup_checklist_hidden)

    def test_a_manager_cannot_hide_the_admins_list(self):
        self.client.force_login(self.manager)
        self.assertEqual(self.client.post(reverse("hide_getting_started")).status_code, 403)
        self.org.refresh_from_db()
        self.assertFalse(self.org.setup_checklist_hidden)

    def test_a_new_organization_is_not_told_all_is_running_smoothly(self):
        self.assertNotContains(self.client.get(reverse(DASHBOARD)), "All systems are running smoothly")

    def test_hiding_the_list_does_not_bring_back_running_smoothly_for_a_new_organization(self):
        # Nothing has ever been collected: hiding the list does not make anything "run".
        self.client.post(reverse("hide_getting_started"))
        self.assertNotContains(self.client.get(reverse(DASHBOARD)), "All systems are running smoothly")
