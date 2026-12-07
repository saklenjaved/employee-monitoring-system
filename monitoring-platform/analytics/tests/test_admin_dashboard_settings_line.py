"""UX-53: the Admin dashboard shows one line about monitoring, not a copy of the settings pages."""
import datetime

from django.urls import reverse

from analytics.tests.test_dashboards import DashboardTestCase
from monitoring.models import MonitoringPolicy
from screenshots.models import ScreenshotPolicy

REMOVED = (
    "Monitoring settings in effect", "Sample interval", "Idle threshold", "Upload interval",
    "Screenshot interval", "Screenshot retention", "Change monitoring", "Change screenshots", "settings-tiles",
)


class MonitoringSettingsLineTests(DashboardTestCase):
    def page(self, user=None):
        return self.get(user or self.admin_a, "dashboard_organization")

    def set_policy(self, organization, **values):
        MonitoringPolicy.objects.update_or_create(organization=organization, defaults=values)

    def test_the_settings_card_and_its_buttons_are_gone(self):
        page = self.page()
        for text in REMOVED:
            self.assertNotContains(page, text)

    def test_the_line_shows_days_hours_and_the_policy_time_zone_and_links_to_settings(self):
        self.set_policy(
            self.org_a, enabled=True, days=[0, 2], start_time=datetime.time(8, 30),
            end_time=datetime.time(17, 15), timezone="Europe/Berlin",
        )
        self.assertContains(
            self.page(),
            f'<a href="{reverse("policy_settings")}">Monitoring: On, Mon, Wed 08:30–17:15 (Europe/Berlin)</a>',
            html=True,
        )

    def test_a_turned_off_policy_says_off_and_shows_no_hours(self):
        self.set_policy(self.org_a, enabled=False, start_time=datetime.time(8, 30))
        page = self.page()
        self.assertContains(page, f'<a href="{reverse("policy_settings")}">Monitoring: Off</a>', html=True)
        self.assertNotContains(page, "08:30–")  # the page also prints a clock time

    def test_another_organizations_policy_is_never_shown(self):
        self.set_policy(self.org_b, enabled=True, start_time=datetime.time(3, 45), timezone="Asia/Tokyo")
        page = self.page()
        self.assertNotContains(page, "03:45–")
        self.assertNotContains(page, "Asia/Tokyo")

    def test_viewing_the_page_creates_no_policy_rows(self):
        MonitoringPolicy.objects.filter(organization=self.org_a).delete()
        ScreenshotPolicy.objects.filter(organization=self.org_a).delete()
        self.assertContains(self.page(), "Monitoring: On, Mon, Tue, Wed, Thu, Fri 09:00–18:00 (UTC)")
        self.assertFalse(MonitoringPolicy.objects.filter(organization=self.org_a).exists())
        self.assertFalse(ScreenshotPolicy.objects.filter(organization=self.org_a).exists())
