"""UX-52 attacks: the Admin dashboard's Screenshots link and count, and the removed "Recent screenshots" card."""
import re
from datetime import timedelta

from django.urls import reverse

from analytics.tests.helpers import make_device
from analytics.tests.test_dashboards import DAY, DashboardTestCase
from analytics.tests.test_employee_detail import at_local
from screenshots.models import ScreenshotStatus
from screenshots.tests.test_pages import make_shot

LINK = re.compile(r'<a href="([^"]*)">Open Screenshots \((\d+)\)</a>')


class ScreenshotLinkAttackTests(DashboardTestCase):
    def setUp(self):
        self.pc = make_device(self.e1, "pc-e1")

    def page(self, user=None, **query):
        return self.get(user or self.admin_a, "dashboard_organization", **query)

    def link(self, response):
        found = LINK.search(response.content.decode())
        self.assertIsNotNone(found, "Open Screenshots link missing")
        return found.group(1).replace("&amp;", "&"), int(found.group(2))

    def test_count_includes_first_and_last_local_minute_but_not_the_next_midnight(self):
        make_shot(self.e1, self.pc, at_local(DAY, 0, 0))
        make_shot(self.e1, self.pc, at_local(DAY, 23, 59))
        make_shot(self.e1, self.pc, at_local(DAY + timedelta(days=1), 0, 0))
        make_shot(self.e1, self.pc, at_local(DAY - timedelta(days=1), 23, 59))
        _, count = self.link(self.page())
        self.assertEqual(count, 2)

    def test_count_with_no_screenshots_is_zero_and_the_link_still_works(self):
        url, count = self.link(self.page())
        self.assertEqual(count, 0)
        self.assertEqual(url, reverse("screenshot_list") + "?start=2026-11-02&end=2026-11-02")

    def test_count_includes_failed_and_pending_rows_like_the_list_does(self):
        make_shot(self.e1, self.pc, at_local(DAY, 9, 0))
        make_shot(self.e1, self.pc, at_local(DAY, 10, 0), status=ScreenshotStatus.FAILED, error_code="x")
        url, count = self.link(self.page())
        self.client.force_login(self.admin_a)
        listing = self.client.get(url)
        self.assertEqual(count, listing.context["page"].paginator.count)

    def test_link_count_matches_what_the_list_shows_for_a_multi_day_range(self):
        for day_offset in (0, 1, 2):
            make_shot(self.e1, self.pc, at_local(DAY + timedelta(days=day_offset), 12, 0))
        make_shot(self.e2, make_device(self.e2, "pc-e2"), at_local(DAY + timedelta(days=3), 12, 0))
        url, count = self.link(self.page(start="2026-11-02", end="2026-11-04"))
        self.assertEqual(count, 3)
        self.client.force_login(self.admin_a)
        self.assertEqual(self.client.get(url).context["page"].paginator.count, 3)

    def test_other_organization_screenshots_never_change_the_count_or_show_up(self):
        make_shot(self.e1, self.pc, at_local(DAY, 9, 0))
        for hour in (9, 10, 11):
            make_shot(self.e_b, make_device(self.e_b, f"pc-b{hour}"), at_local(DAY, hour, 0))
        _, count = self.link(self.page())
        self.assertEqual(count, 1)
        _, count_b = self.link(self.page(self.admin_b))
        self.assertEqual(count_b, 3)

    def test_client_sent_organization_id_is_ignored(self):
        make_shot(self.e_b, make_device(self.e_b, "pc-b"), at_local(DAY, 9, 0))
        _, count = self.link(self.page(organization=self.org_b.pk, organization_id=self.org_b.pk))
        self.assertEqual(count, 0)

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

    def test_hostile_range_values_are_not_echoed_raw_into_the_link(self):
        page = self.page(start='"><script>alert(1)</script>', end="javascript:alert(1)")
        body = page.content.decode()
        self.assertNotIn("<script>alert(1)</script>", body)
        self.assertEqual(page.status_code, 200)
        url, _ = self.link(page)
        self.assertNotIn("javascript:", url)
        self.assertNotIn("<", url)

    def test_start_only_range_links_to_a_valid_single_day(self):
        make_shot(self.e1, self.pc, at_local(DAY, 9, 0))
        url, count = self.link(self.page(start="2026-11-02", end=""))
        self.assertEqual(count, 1)
        self.client.force_login(self.admin_a)
        self.assertEqual(self.client.get(url).context["page"].paginator.count, 1)

    def test_roles_other_than_admin_cannot_open_the_page_that_holds_the_count(self):
        make_shot(self.e1, self.pc, at_local(DAY, 9, 0))
        for user in (self.manager1, self.e1, self.super_admin):
            page = self.page(user)
            self.assertEqual(page.status_code, 403, user.email)
            self.assertNotContains(page, "Open Screenshots", status_code=403)

    def test_anonymous_is_sent_to_sign_in(self):
        page = self.client.get(reverse("dashboard_organization"))
        self.assertEqual(page.status_code, 302)
        self.assertIn("login", page["Location"])

    def test_screenshot_list_is_not_reachable_by_an_employee_through_the_dashboard_link(self):
        make_shot(self.e1, self.pc, at_local(DAY, 9, 0))
        self.client.force_login(self.e1)
        response = self.client.get(reverse("screenshot_list") + "?start=2026-11-02&end=2026-11-02")
        self.assertEqual(response.status_code, 403)
