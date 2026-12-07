"""UX-52: the Admin dashboard has no list of recent screenshots. Screenshots has one home, its own page.

UX-55 removed the "Open Screenshots (n)" link from the Screenshot activity card, so the dashboard no longer
links to the Screenshots page at all. The sidebar is the only way there.
"""
from django.urls import reverse
from analytics.tests.test_employee_detail import at_local

from analytics.tests.helpers import make_device
from analytics.tests.test_dashboards import DAY, DashboardTestCase
from screenshots.tests.test_pages import make_shot


class NoRecentScreenshotsOnDashboardTests(DashboardTestCase):
    def setUp(self):
        self.shot = make_shot(self.e1, make_device(self.e1, "pc-e1"), at_local(DAY, 11, 0))

    def page(self, **query):
        return self.get(self.admin_a, "dashboard_organization", **query)

    def test_no_recent_screenshots_card_and_no_link_to_one_screenshot(self):
        page = self.page()
        self.assertNotContains(page, "Recent screenshots")
        self.assertNotContains(page, reverse("screenshot_detail", args=[self.shot.pk]))

    def test_screenshot_activity_card_has_no_link_that_repeats_the_sidebar(self):
        page = self.page(start="2026-11-20", end="2026-11-26")
        # UX-56: the Screenshot activity card moved to the Screenshots home page, so it is not on the dashboard.
        self.assertNotContains(page, "Screenshot activity")
        self.assertNotContains(page, "Open Screenshots")
        self.assertNotContains(page, reverse("screenshot_list") + "?start=2026-11-20&amp;end=2026-11-26")
