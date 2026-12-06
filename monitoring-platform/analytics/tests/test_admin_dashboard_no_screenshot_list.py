"""UX-52: the Admin dashboard has no list of recent screenshots. Screenshots has one home, its own page."""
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

    def test_screenshot_activity_still_links_to_the_list_for_the_selected_range(self):
        page = self.page(start="2026-11-20", end="2026-11-26")
        self.assertContains(page, reverse("screenshot_list") + "?start=2026-11-20&amp;end=2026-11-26")

    def test_screenshot_activity_link_shows_the_count_for_the_range(self):
        page = self.page()
        self.assertContains(page, "Open Screenshots (1)")

    def test_other_organizations_screenshots_are_not_counted(self):
        make_shot(self.e_b, make_device(self.e_b, "pc-b"), at_local(DAY, 11, 0))
        self.assertContains(self.page(), "Open Screenshots (1)")
