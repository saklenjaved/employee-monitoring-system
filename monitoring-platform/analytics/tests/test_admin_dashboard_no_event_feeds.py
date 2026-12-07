"""UX-51: the Admin dashboard has no "Live activity" or "Recent events" card, no polling, no pager."""
import re

from django.urls import reverse

from analytics.tests.helpers import app, make_device, at
from analytics.tests.test_dashboards import DashboardTestCase
from audit.services import record_event

GONE_TEXT = (
    "Live activity", "Latest reported events", "Recent events", "Account, device and monitoring events",
    "View all activity", "No app or website activity has been reported yet.",
    "No account, device or monitoring activity yet", "recent-activity", "activity-title",
    "Recent events pages", "ra-pager", "ra-item", "act-row", "act-list", "row-three",
)


class NoEventFeedTests(DashboardTestCase):
    def setUp(self):
        device = make_device(self.e1, "pc-e1")
        for hour in range(9, 13):
            app(device, at(hour), name="unique-live-app.exe")
        for index in range(12):
            record_event(self.admin_a, "organization.created", organization=self.org_a, detail=f"feed-marker-{index}")
        record_event(self.admin_b, "organization.created", organization=self.org_b, detail="org-b-secret-event")

    def page(self, **query):
        return self.get(self.admin_a, "dashboard_organization", **query)

    def test_no_leftover_text_markup_or_css(self):
        page = self.page()
        self.assertEqual(page.status_code, 200)
        for gone in GONE_TEXT:
            self.assertNotContains(page, gone)

    def test_no_htmx_polling_on_the_page(self):
        page = self.page()
        # Other sections poll on purpose (key numbers 10s, employees 30s). Only the removed 15s card must be gone.
        self.assertNotContains(page, "every 15s")
        self.assertNotContains(page, 'hx-select="#recent-activity"')
        self.assertNotContains(page, 'id="recent-activity"')

    def test_no_event_detail_text_leaks_into_the_page(self):
        page = self.page()
        self.assertNotContains(page, "feed-marker-")
        self.assertNotContains(page, "org-b-secret-event")

    def test_other_sections_still_render(self):
        page = self.page()
        for kept in ("Top applications", "Team performance", "Employees"):
            self.assertContains(page, kept)
        self.assertContains(page, "Erin One")
        self.assertContains(page, "chrome.exe")  # Top applications, from the daily usage rollup

    def test_monitoring_overview_and_team_performance_share_a_two_column_row(self):
        # UX-56: Team performance moved up beside Monitoring overview, and Top applications has its own row.
        html = self.page().content.decode()
        self.assertIn("row row-two", html)
        start = html.index('aria-label="Monitoring overview and team performance"')
        section = html[start:html.index("</section>", start)]
        self.assertEqual(section.count('class="card"'), 2)
        self.assertIn("Monitoring overview", section)
        self.assertIn("Team performance", section)

    def test_other_organizations_data_never_shows(self):
        page = self.page()
        for secret in ("Bea Secret", "secret-b.exe", "e@b.test", "Other"):
            self.assertNotContains(page, secret)

    def test_the_removed_polling_url_is_not_reachable_for_other_roles(self):
        url = reverse("dashboard_organization")
        for user in (self.manager1, self.e1, self.super_admin):
            self.client.force_login(user)
            self.assertEqual(self.client.get(url, {"page": "2"}).status_code, 403)

    def test_anonymous_is_redirected(self):
        self.client.logout()
        response = self.client.get(reverse("dashboard_organization"))
        self.assertEqual(response.status_code, 302)

    def test_hostile_query_strings_do_not_break_the_page(self):
        hostile = (
            {"page": "2"}, {"page": "-1"}, {"page": "abc"}, {"page": "999999999999999999999"},
            {"page": "<script>alert(1)</script>"}, {"page": ["1", "2"]}, {"group": "<b>x</b>"},
            {"start": "not-a-date", "end": "2026-13-45"}, {"page": "2", "start": "2026-11-02", "end": "2026-11-02"},
        )
        for query in hostile:
            with self.subTest(query=query):
                page = self.page(**query)
                self.assertEqual(page.status_code, 200)
                self.assertNotContains(page, "<script>alert(1)</script>")
                self.assertContains(page, "Top applications")
                self.assertNotContains(page, "Recent events")

    def test_hostile_query_is_not_reflected_into_any_link(self):
        page = self.page(page="2", marker="zzreflectzz")
        self.assertNotContains(page, "page=2#")
        self.assertNotIn("recent-activity", page.content.decode())
        self.assertIsNone(re.search(r'href="\?[^"]*page=', page.content.decode()))

    def test_context_has_no_pager_variables(self):
        page = self.page(page="2")
        self.assertNotIn("activity_query", page.context)
        self.assertFalse(hasattr(page.context["command"].get("screenshots", {}), "recent"))
        self.assertNotIn("recent", page.context["command"]["screenshots"])
