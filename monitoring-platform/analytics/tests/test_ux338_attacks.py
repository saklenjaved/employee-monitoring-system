"""UX-338 attacks: times to the second on every page, honest freshness, and a refresh that leaks nothing."""
import html
import json
import re
import shutil
import subprocess
import unittest
from datetime import datetime, timedelta, timezone
from io import StringIO
from pathlib import Path
from unittest import mock

from django.conf import settings
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone as dj_timezone

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics import summaries
from analytics.models import ActivityDaily, ItemUsageDaily, SummaryRun
from analytics.summaries import totals_freshness
from analytics.tests.helpers import app, make_device
from monitoring.services import report_zone
from productivity.models import ClassificationRule
from workforce.models import Team, UserTeam

NOW = datetime(2026, 12, 10, 4, 35, 0, tzinfo=timezone.utc)
NODE = shutil.which("node")


def built_at(moment):
    SummaryRun.objects.update_or_create(pk=1, defaults={"started_at": moment})


def today():
    return dj_timezone.now().astimezone(report_zone()).date()


def add_usage(user, name, seconds):
    ItemUsageDaily.objects.create(
        organization=user.organization, user=user, date=today(), item_type="app", name=name, seconds=seconds
    )


def make_team(org, name, member):
    team = Team.objects.create(organization=org, name=name)
    UserTeam.objects.create(organization=org, team=team, user=member)
    return team


def region(page, element_id):
    """The HTML of one <section> or <div> with this id, up to its matching end tag."""
    start = re.search(r"<(section|div)\b[^>]*\bid=\"%s\"" % element_id, page)
    assert start, f"no element with id {element_id}"
    tag, depth = start.group(1), 0
    for found in re.finditer(r"<(/?)%s\b" % tag, page[start.start():]):
        depth += -1 if found.group(1) else 1
        if depth == 0:
            return page[start.start(): start.start() + found.end()]
    raise AssertionError(f"element {element_id} is not closed")


class Orgs(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org A")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org, "Asha Admin")
        cls.employee = make_user("emp@a.test", Role.EMPLOYEE, cls.org, "Esha Employee")
        cls.manager = make_user("man@a.test", Role.MANAGER, cls.org, "Mani Manager")
        cls.team = make_team(cls.org, "Alpha team", cls.employee)
        cls.other = make_org("Org B")
        cls.other_employee = make_user("emp@b.test", Role.EMPLOYEE, cls.other, "Bhavna Other")
        cls.other_team = make_team(cls.other, "Bravo secret team", cls.other_employee)

    def dashboard(self, query=""):
        self.client.force_login(self.admin)
        return self.client.get(reverse("dashboard_organization") + query).content.decode()

    def poll_url(self, page):
        """The address the open page asks for every 30 seconds."""
        tag = re.search(r"<section[^>]*id=\"employee-monitoring\"[^>]*>", page).group(0)
        return html.unescape(re.search(r"hx-get=\"([^\"]*)\"", tag).group(1))


class SameTimeFormatEverywhereTests(Orgs):
    def test_dashboard_people_and_top_applications_show_seconds_over_an_hour(self):
        add_usage(self.employee, "code.exe", 7509)
        page = self.dashboard()
        self.assertIn("2h 05m 09s", region(page, "employee-monitoring"))
        self.assertIn("2h 05m 09s", region(page, "top-applications"))

    def test_activity_timeline_length_on_the_employee_page_uses_the_same_format(self):
        device = make_device(self.employee)
        app(device, dj_timezone.now(), name="code.exe", seconds=90)
        self.client.force_login(self.admin)
        page = self.client.get(reverse("dashboard_employee", args=[self.employee.pk])).content.decode()
        timeline = re.search(r"id=\"timeline-list\">.*?</table>", page, re.S).group(0)
        self.assertIn("1m 30s", timeline)
        self.assertNotIn("90 s", timeline)


@unittest.skipUnless(NODE, "needs node to run static/js/app.js")
class ChartTimeFormatTests(SimpleTestCase):
    def test_the_trend_table_shows_seconds_like_the_rest_of_the_product(self):
        source = (Path(settings.BASE_DIR) / "static" / "js" / "app.js").read_text(encoding="utf-8")
        # The helpers between the category list and the chart drawing, run as the browser would run them.
        helpers = source[source.index("var CATEGORIES"): source.index("function drawTrend")]
        # 7509 s is 2 h 05 min 09 s. The server sends hours rounded to 6 places: 2.085833.
        data = {
            "labels": ["2026-12-10"],
            "series": {"productive": [2.085833], "neutral": [0], "unproductive": [0], "unclassified": [0]},
            "idle_hours": [0],
            "activity_percent": [None],
        }
        script = helpers + "\nvar table = {}; fillTable(table, %s); process.stdout.write(table.innerHTML);" % json.dumps(data)
        shown = subprocess.run([NODE, "-e", script], capture_output=True, text=True, check=True, timeout=60).stdout
        self.assertIn("2h 05m 09s", shown)


class FreshnessHonestyTests(Orgs):
    def test_a_pass_that_took_ten_minutes_does_not_call_its_old_totals_up_to_date(self):
        """The first employee's total was read at the start; stamping the end time hides how old it is."""
        for user in (self.employee, self.other_employee):
            app(make_device(user), NOW, seconds=30)
        clock = [NOW]
        real_rebuild_day = summaries.rebuild_day

        def slow_rebuild_day(user, day):
            real_rebuild_day(user, day)
            clock[0] += timedelta(minutes=5)

        with mock.patch("django.utils.timezone.now", side_effect=lambda: clock[0]):
            with mock.patch("analytics.summaries.rebuild_day", side_effect=slow_rebuild_day):
                summaries.rebuild_recent(since_hours=24 * 3650)
            self.assertTrue(totals_freshness()["stale"])

    def test_a_failing_loop_pass_keeps_the_old_time_and_prints_no_event_data(self):
        old = dj_timezone.now() - timedelta(hours=1)
        built_at(old)
        app(make_device(self.employee), dj_timezone.now())
        out, err = StringIO(), StringIO()
        with mock.patch("analytics.summaries.rebuild_day", side_effect=RuntimeError("private window title")):
            with mock.patch("time.sleep", side_effect=KeyboardInterrupt):
                call_command("build_summaries", every=15, stdout=out, stderr=err)
        self.assertEqual(totals_freshness(), {"updated_at": old, "stale": True})
        self.assertNotIn("private window title", out.getvalue() + err.getvalue())

    def test_a_single_failing_run_for_the_scheduled_task_fails_loudly_and_records_nothing(self):
        app(make_device(self.employee), dj_timezone.now())
        with mock.patch("analytics.summaries.rebuild_day", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                call_command("build_summaries", stdout=StringIO())
        self.assertFalse(SummaryRun.objects.exists())

    def test_two_passes_keep_one_time_row_and_count_the_time_once(self):
        app(make_device(self.employee), dj_timezone.now(), seconds=30)
        call_command("build_summaries", stdout=StringIO())
        first = SummaryRun.objects.get().started_at
        call_command("build_summaries", stdout=StringIO())
        self.assertGreater(SummaryRun.objects.get().started_at, first)
        total = sum(ItemUsageDaily.objects.filter(user=self.employee).values_list("seconds", flat=True))
        self.assertEqual(total, 30)

    def test_the_warning_shows_the_date_across_indian_midnight(self):
        # 30 November 18:30:05 UTC is already 1 December in India.
        built_at(datetime(2026, 11, 30, 18, 30, 5, tzinfo=timezone.utc))
        self.assertIn("Last updated 1 Dec, 00:00:05 IST.", self.dashboard())


class OpenDashboardRefreshTests(Orgs):
    def test_the_refresh_brings_new_times_to_all_three_panels(self):
        built_at(dj_timezone.now())
        url = self.poll_url(self.dashboard())
        add_usage(self.employee, "newapp.exe", 3723)
        ClassificationRule.objects.create(
            organization=self.org, item_type="app", pattern="newapp.exe", category="productive"
        )
        ActivityDaily.objects.create(organization=self.org, user=self.employee, date=today(), active_seconds=60)
        refreshed = self.client.get(url, HTTP_HX_REQUEST="true").content.decode()
        self.assertIn("1h 02m 03s", region(refreshed, "employee-monitoring"))
        self.assertIn("newapp.exe", region(refreshed, "top-applications"))
        self.assertIn("100%", region(refreshed, "team-performance"))  # the team's only app time is now productive
        self.assertEqual(refreshed.count('id="top-applications"'), 1)

    def test_a_dashboard_left_open_starts_warning_when_the_builder_stops(self):
        built_at(dj_timezone.now())
        page = self.dashboard()
        self.assertNotIn("Totals may be out of date", page)
        built_at(dj_timezone.now() - timedelta(minutes=3))
        refreshed = self.client.get(self.poll_url(page), HTTP_HX_REQUEST="true").content.decode()
        self.assertIn("Totals may be out of date", region(refreshed, "employee-monitoring"))

    def test_the_refresh_keeps_the_chosen_range(self):
        url = self.poll_url(self.dashboard("?preset=week&group=not_connected"))
        self.assertIn("preset=week", url)
        self.assertIn("group=not_connected", url)

    def test_the_refresh_never_carries_another_organizations_data(self):
        add_usage(self.other_employee, "othersecret.exe", 500)
        url = self.poll_url(self.dashboard())
        refreshed = self.client.get(
            url + f"&organization_id={self.other.pk}&employee_id={self.other_employee.pk}", HTTP_HX_REQUEST="true"
        ).content.decode()
        for secret in ("Bhavna Other", "Bravo secret team", "othersecret.exe", "Org B"):
            self.assertNotIn(secret, refreshed)
        self.assertIn("Alpha team", region(refreshed, "team-performance"))

    def test_manager_employee_and_anonymous_get_nothing_from_the_refresh_address(self):
        add_usage(self.employee, "private.exe", 500)
        url = self.poll_url(self.dashboard())
        for user in (self.manager, self.employee):
            self.client.force_login(user)
            response = self.client.get(url, HTTP_HX_REQUEST="true")
            self.assertEqual(response.status_code, 403, user)
            self.assertNotIn(b"private.exe", response.content)
        self.client.logout()
        response = self.client.get(url, HTTP_HX_REQUEST="true")
        # A background refresh is sent to sign-in with a header, not a 302, and gets an empty body.
        self.assertIn("/login/", response["HX-Redirect"])
        self.assertEqual(response.content, b"")

    def test_a_deactivated_organizations_open_dashboard_stops_receiving_data(self):
        add_usage(self.employee, "private.exe", 500)
        url = self.poll_url(self.dashboard())
        self.org.is_active = False
        self.org.save()
        response = self.client.get(url, HTTP_HX_REQUEST="true")
        self.assertIn("/login/", response["HX-Redirect"])
        self.assertEqual(response.content, b"")
