"""UX-54: the Admin dashboard has no bottom "System status" bar. Problems stay in Needs attention."""
from datetime import timedelta

from django.utils import timezone

from analytics.tests.test_dashboards import DashboardTestCase
from devices.models import Device

REMOVED = (
    "System status", "All systems are running smoothly", "Some devices need attention",
    "Monitoring starts:", "status-bar",
)


class NoStatusBarTests(DashboardTestCase):
    def page(self):
        return self.get(self.admin_a, "dashboard_organization")

    def test_the_bar_is_gone_when_nothing_is_wrong(self):
        Device.objects.filter(organization=self.org_a).delete()
        page = self.page()
        for text in REMOVED:
            self.assertNotContains(page, text)

    def test_the_bar_is_gone_and_the_error_is_still_reported_when_a_device_has_one(self):
        Device.objects.create(
            organization=self.org_a, user=self.e1, name="PC-ERR", last_error_code="sync_failed",
            credential_expires_at=timezone.now() + timedelta(days=30),
        )
        page = self.page()
        for text in REMOVED:
            self.assertNotContains(page, text)
        self.assertContains(page, "reported an error on the last check")
