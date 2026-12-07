"""UX-52 and UX-55 attacks: the Admin dashboard's screenshot figures and the removed Screenshots link.

UX-55 removed "Open Screenshots (n)". The dashboard must not link to the list, must not carry a list of
screenshots in its context, and the list itself must still refuse other roles and other organizations.
"""
from django.urls import reverse

from analytics.tests.helpers import make_device
from analytics.tests.test_dashboards import DAY, DashboardTestCase
from analytics.tests.test_employee_detail import at_local
from screenshots.models import ScreenshotStatus
from screenshots.tests.test_pages import make_shot


class ScreenshotLinkAttackTests(DashboardTestCase):
    def setUp(self):
        self.pc = make_device(self.e1, "pc-e1")

    def page(self, user=None, **query):
        return self.get(user or self.admin_a, "dashboard_organization", **query)

    def test_dashboard_has_no_link_to_the_screenshot_list_for_any_range(self):
        make_shot(self.e1, self.pc, at_local(DAY, 9, 0))
        page = self.page(start="2026-11-02", end="2026-11-02")
        self.assertNotContains(page, reverse("screenshot_list") + "?")
        self.assertNotContains(page, "Open Screenshots")

    def test_hostile_range_values_cannot_run_in_the_page(self):
        page = self.page(start='"><script>alert(1)</script>', end="javascript:alert(1)")
        self.assertEqual(page.status_code, 200)
        html = page.content.decode()
        # The bad dates are put back, escaped, in the date boxes. They must never become markup or a link.
        self.assertNotIn("<script>alert(1)</script>", html)
        for attribute in ("href", "src", "action", "hx-get"):
            self.assertNotIn(f'{attribute}="javascript:', html)

    def test_no_employee_name_or_screenshot_link_for_any_status(self):
        make_shot(self.e3, make_device(self.e3, "pc-e3"), at_local(DAY, 9, 0))
        failed = make_shot(self.e1, self.pc, at_local(DAY, 10, 0), status=ScreenshotStatus.FAILED, error_code="x")
        page = self.page()
        self.assertNotContains(page, "/screenshots/" + str(failed.pk))
        self.assertNotContains(page, reverse("screenshot_detail", args=[failed.pk]))
        self.assertNotContains(page, "Recent screenshots")
        self.assertNotContains(page, "No screenshots yet")
        self.assertNotContains(page, "Bea Secret")

    def test_context_no_longer_carries_a_screenshot_list(self):
        make_shot(self.e1, self.pc, at_local(DAY, 9, 0))
        shots = self.page().context["command"]["screenshots"]
        self.assertNotIn("recent", shots)
        self.assertEqual(shots["in_range"], 1)

    def test_client_sent_organization_id_is_ignored(self):
        make_shot(self.e_b, make_device(self.e_b, "pc-b"), at_local(DAY, 9, 0))
        page = self.page(organization=self.org_b.pk, organization_id=self.org_b.pk)
        self.assertEqual(page.context["command"]["screenshots"]["in_range"], 0)

    def test_other_organization_screenshots_never_reach_the_figures(self):
        make_shot(self.e1, self.pc, at_local(DAY, 9, 0))
        for hour in (9, 10, 11):
            make_shot(self.e_b, make_device(self.e_b, f"pc-b{hour}"), at_local(DAY, hour, 0))
        shots_a = self.page(self.admin_a).context["command"]["screenshots"]
        self.assertEqual(shots_a["in_range"], 1)
        self.assertEqual(sum(shots_a["per_day"]["counts"]), 1)
        shots_b = self.page(self.admin_b).context["command"]["screenshots"]
        self.assertEqual(shots_b["in_range"], 3)
        self.assertEqual(sum(shots_b["per_day"]["counts"]), 3)

    def test_roles_other_than_admin_cannot_open_the_dashboard(self):
        for user in (self.manager1, self.e1, self.super_admin):
            self.assertEqual(self.page(user).status_code, 403, user.email)

    def test_anonymous_is_sent_to_sign_in(self):
        page = self.client.get(reverse("dashboard_organization"))
        self.assertEqual(page.status_code, 302)
        self.assertIn("login", page["Location"])

    def test_screenshot_list_is_not_reachable_by_an_employee(self):
        make_shot(self.e1, self.pc, at_local(DAY, 9, 0))
        self.client.force_login(self.e1)
        response = self.client.get(reverse("screenshot_list") + "?start=2026-11-02&end=2026-11-02")
        self.assertEqual(response.status_code, 403)
