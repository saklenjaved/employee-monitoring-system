"""UX-63: the Admin dashboard organization chart shows exactly the selected dates. Team and own charts still widen."""
from datetime import date
from unittest import mock

from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics import services
from analytics.models import ItemUsageDaily
from productivity.services import create_rule
from workforce.models import Team, UserTeam

TODAY = date(2026, 11, 10)


def usage(user, day, seconds, name="code.exe"):
    ItemUsageDaily.objects.create(
        organization=user.organization, user=user, date=day, item_type="app", name=name, seconds=seconds
    )


class OrgTrendExactRangeTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org, cls.other = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.other)
        cls.emp = make_user("e@a.test", Role.EMPLOYEE, cls.org)
        cls.emp_b = make_user("e@b.test", Role.EMPLOYEE, cls.other)
        cls.team = Team.objects.create(organization=cls.org, name="Support")
        UserTeam.objects.create(organization=cls.org, team=cls.team, user=cls.emp)
        create_rule(cls.admin, cls.org, "app", "code.exe", "productive")
        usage(cls.emp, TODAY, 3600)
        usage(cls.emp, date(2026, 11, 9), 7200)  # yesterday
        usage(cls.emp, date(2026, 11, 4), 1800)  # 6 days ago
        usage(cls.emp, date(2026, 11, 3), 5400)  # 7 days ago
        usage(cls.emp_b, TODAY, 9 * 3600)

    def org_trend(self, user=None, **params):
        self.client.force_login(user or self.admin)
        with mock.patch("analytics.dashboards._today_for", return_value=TODAY):
            return self.client.get(reverse("trend_organization"), params)

    def test_today_preset_charts_one_day_with_todays_hours_only(self):
        data = self.org_trend(preset="day").json()
        self.assertEqual(data["labels"], ["2026-11-10"])
        self.assertEqual(data["series"]["productive"], [1.0])

    def test_default_with_no_parameters_is_today_only(self):
        data = self.org_trend().json()
        self.assertEqual(data["labels"], ["2026-11-10"])

    def test_week_preset_is_exactly_seven_days_and_excludes_the_eighth(self):
        data = self.org_trend(preset="week").json()
        self.assertEqual(data["labels"][0], "2026-11-04")
        self.assertEqual(len(data["labels"]), 7)
        self.assertEqual(data["series"]["productive"], [0.5, 0, 0, 0, 0, 2.0, 1.0])

    def test_month_preset_is_exactly_thirty_days(self):
        data = self.org_trend(preset="month").json()
        self.assertEqual(len(data["labels"]), 30)
        self.assertEqual(data["labels"][0], "2026-10-12")
        self.assertEqual(data["labels"][-1], "2026-11-10")

    def test_custom_two_day_range_is_two_days(self):
        data = self.org_trend(start="2026-11-09", end="2026-11-10").json()
        self.assertEqual(data["labels"], ["2026-11-09", "2026-11-10"])
        self.assertEqual(data["series"]["productive"], [2.0, 1.0])

    def test_single_start_date_alone_is_one_day(self):
        data = self.org_trend(start="2026-11-09").json()
        self.assertEqual(data["labels"], ["2026-11-09"])

    def test_invalid_range_falls_back_to_today_not_two_weeks(self):
        data = self.org_trend(start="2026-11-10", end="2026-11-01").json()
        self.assertEqual(data["labels"], ["2026-11-10"])

    def test_garbage_dates_fall_back_to_today_only(self):
        data = self.org_trend(start="nonsense", end="x").json()
        self.assertEqual(data["labels"], ["2026-11-10"])

    def test_future_day_is_one_day_with_no_hours(self):
        data = self.org_trend(start="2026-12-01", end="2026-12-01").json()
        self.assertEqual(data["labels"], ["2026-12-01"])
        self.assertEqual(data["series"]["productive"], [0])

    def test_other_organizations_hours_never_appear(self):
        data = self.org_trend(preset="day").json()
        self.assertEqual(data["series"]["unclassified"], [0])
        self.assertEqual(data["series"]["productive"], [1.0])

    def test_other_admin_sees_only_own_org_with_exact_range(self):
        data = self.org_trend(user=self.admin_b, preset="day").json()
        self.assertEqual(data["labels"], ["2026-11-10"])
        self.assertEqual(data["series"]["unclassified"], [9.0])
        self.assertEqual(data["series"]["productive"], [0])

    def test_organization_id_in_query_is_ignored(self):
        data = self.org_trend(preset="day", organization_id=self.other.pk).json()
        self.assertEqual(data["series"]["productive"], [1.0])
        self.assertEqual(data["series"]["unclassified"], [0])

    def test_employee_cannot_read_organization_trend(self):
        self.assertEqual(self.org_trend(user=self.emp, preset="day").status_code, 403)

    def test_team_trend_still_widens_to_two_weeks_for_today(self):
        self.client.force_login(self.admin)
        with mock.patch("analytics.dashboards._today_for", return_value=TODAY):
            data = self.client.get(reverse("trend_team", args=[self.team.pk]), {"preset": "day"}).json()
        self.assertEqual(len(data["labels"]), services.TREND_MIN_DAYS)
        self.assertEqual(data["labels"][-1], "2026-11-10")

    def test_own_trend_still_widens_to_two_weeks_for_today(self):
        self.client.force_login(self.emp)
        with mock.patch("analytics.dashboards._today_for", return_value=TODAY):
            data = self.client.get(reverse("trend_me"), {"preset": "day"}).json()
        self.assertEqual(len(data["labels"]), services.TREND_MIN_DAYS)

    def test_dashboard_page_passes_selected_preset_to_the_chart_url(self):
        self.client.force_login(self.admin)
        with mock.patch("analytics.dashboards._today_for", return_value=TODAY):
            page = self.client.get(reverse("dashboard_organization"), {"preset": "week"})
        self.assertContains(page, "trend.json?preset=week")
