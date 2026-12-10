"""UX-370: the person page's timeline shows every application change, 200 on a page, newest first."""
import re
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics.services import activity_timeline
from analytics.tests.test_employee_detail import at_local, today_in_display_zone
from analytics.tests.test_employee_live import add_sample
from devices.tests.test_setup import make_device
from screenshots.models import ScreenshotPolicy
from screenshots.tests.test_pages import make_shot
from workforce.models import Team, UserTeam


class TimelinePagingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org A")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org, "Admin A")
        cls.emp = make_user("e@a.test", Role.EMPLOYEE, cls.org, "Employee A")
        cls.today = today_in_display_zone()
        device = make_device(cls.emp)
        # 450 changes, one a minute from 00:00: app0 is the oldest, app449 the newest. Each has its sample.
        for number in range(450):
            when = at_local(cls.today, number // 60, number % 60)
            add_sample(device, f"app{number}", "idle" if number == 0 else "active", when)

    def apps(self, page):
        return [row["app"] for row in activity_timeline(self.emp, self.today, self.today, page)]

    def test_every_change_appears_once_across_the_pages_newest_first(self):
        # The old code read only 600 events, so samples crowded out application changes.
        everything = self.apps(1) + self.apps(2) + self.apps(3)
        self.assertEqual(everything, [f"app{number}" for number in range(449, -1, -1)])

    def test_the_oldest_row_on_the_last_page_keeps_its_state(self):
        rows = list(activity_timeline(self.emp, self.today, self.today, 3))
        self.assertEqual(rows[-1]["state"], "idle")
        self.assertEqual(rows[0]["state"], "active")

    def test_a_bad_page_number_does_not_fail(self):
        for value in (None, "", "abc"):
            self.assertEqual(self.apps(value)[0], "app449", value)
        for value in ("999", "0", "-1"):
            self.assertEqual(self.apps(value)[-1], "app0", value)

    def test_dates_with_no_activity_give_an_empty_page(self):
        day = self.today - timedelta(days=30)
        self.assertEqual(list(activity_timeline(self.emp, day, day, 5)), [])

    def get(self, query, user=None):
        self.client.force_login(user or self.admin)
        return self.client.get(reverse("dashboard_employee", args=[self.emp.pk]) + query)

    def timeline_html(self, response):
        html = response.content.decode()
        return html[html.index('id="panel-timeline"'):html.index('id="panel-attendance"')]

    def test_pager_links_keep_the_dates_and_reopen_the_tab(self):
        day = self.today.isoformat()
        html = self.timeline_html(self.get(f"?start={day}&end={day}&timeline_page=2"))
        self.assertIn("Showing 201 to 400 of 450.", html)
        links = re.findall(r'href="(\?[^"]*)"', html)
        self.assertEqual(
            links,
            [f"?start={day}&amp;end={day}&amp;timeline_page=1#timeline",
             f"?start={day}&amp;end={day}&amp;timeline_page=3#timeline"],
        )
        self.assertNotIn("hx-boost", html)

    def test_the_tab_counts_all_changes_not_only_this_page(self):
        day = self.today.isoformat()
        response = self.get(f"?start={day}&end={day}")
        self.assertContains(response, 'id="live-count-timeline" data-live>450<')

    def test_script_text_in_the_address_is_not_put_into_the_links(self):
        response = self.get('?x="><script>alert(1)</script>&timeline_page=2')
        self.assertNotContains(response, "<script>alert(1)</script>")

    def test_another_organization_cannot_page_through_it(self):
        other = make_user("admin@b.test", Role.ADMIN, make_org("Org B"), "Admin B")
        self.assertEqual(self.get("?timeline_page=2", other).status_code, 404)


class ScreenshotPagingTests(TestCase):
    """UX-371: every screenshot in the dates can be reached, 25 on a page, newest first."""

    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org A")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org, "Admin A")
        cls.emp = make_user("e@a.test", Role.EMPLOYEE, cls.org, "Employee A")
        cls.day = today_in_display_zone()
        device = make_device(cls.emp)
        cls.newest_first = [
            make_shot(cls.emp, device, at_local(cls.day, number // 60, number % 60)).pk for number in range(55)
        ][::-1]

    def panel(self, query="", user=None):
        self.client.force_login(user or self.admin)
        response = self.client.get(reverse("dashboard_employee", args=[self.emp.pk]) + query)
        self.assertEqual(response.status_code, 200)
        html = response.content.decode()
        return html[html.index('id="panel-screenshots"'):html.index('id="panel-timeline"')]

    def shown(self, html):
        links = [reverse("screenshot_detail", args=[pk]) for pk in self.newest_first]
        found = re.findall(r'class="shot" href="([^"]+)"', html)
        return [self.newest_first[links.index(link)] for link in found]

    def test_the_pages_hold_every_screenshot_once_newest_first(self):
        pages = [self.shown(self.panel(f"?screenshot_page={number}")) for number in (1, 2, 3)]
        self.assertEqual(sum(pages, []), self.newest_first)
        self.assertEqual([len(page) for page in pages], [25, 25, 5])

    def test_links_reopen_the_screenshots_tab_and_keep_the_other_pager(self):
        html = self.panel("?timeline_page=3&screenshot_page=2")
        self.assertIn('href="?timeline_page=3&amp;screenshot_page=1#screenshots"', html)

    def test_a_manager_who_may_not_view_gets_no_screenshots_or_pager(self):
        manager = make_user("m@a.test", Role.MANAGER, self.org, "Manager")
        team = Team.objects.create(organization=self.org, name="T")
        for person in (manager, self.emp):
            UserTeam.objects.create(organization=self.org, team=team, user=person)
        ScreenshotPolicy.objects.create(organization=self.org, managers_can_view=False)
        html = self.panel("?screenshot_page=2", manager)
        self.assertEqual(self.shown(html), [])
        self.assertNotIn("screenshot_page=", html)


class FilterMessageTests(TestCase):
    """UX-373: a filter that matches nothing on the page says so, in a part the refresh does not replace."""

    def test_the_message_place_is_there_empty_and_outside_the_refreshed_part(self):
        organization = make_org("Org A")
        admin = make_user("admin@a.test", Role.ADMIN, organization, "Admin A")
        employee = make_user("e@a.test", Role.EMPLOYEE, organization, "Employee A")
        self.client.force_login(admin)
        page = self.client.get(reverse("dashboard_employee", args=[employee.pk])).content.decode()
        message = '<p class="muted" id="timeline-none" role="status"></p>'
        self.assertEqual(page.count(message), 1)
        self.assertLess(page.index(message), page.index('id="live-timeline"'))
