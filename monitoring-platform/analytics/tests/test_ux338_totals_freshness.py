"""UX-338: the Admin dashboard says how old its activity totals are, to the second."""
from datetime import datetime, timedelta, timezone
from unittest import mock

from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone as dj_timezone

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics.models import SummaryRun
from analytics.summaries import rebuild_recent, totals_freshness
from analytics.templatetags.analytics_extras import duration
from analytics.tests.helpers import make_device
from monitoring.models import MonitoringEvent, MonitoringPolicy

NOW = datetime(2026, 12, 10, 4, 35, 0, tzinfo=timezone.utc)
WARNING = "Totals may be out of date"


def built_at(moment):
    SummaryRun.objects.update_or_create(pk=1, defaults={"started_at": moment})


class FreshnessTests(TestCase):
    def test_never_built_is_stale_with_no_time(self):
        self.assertEqual(totals_freshness(NOW), {"updated_at": None, "stale": True})

    def test_two_minutes_exactly_is_not_stale_and_one_second_more_is(self):
        built_at(NOW - timedelta(minutes=2))
        self.assertFalse(totals_freshness(NOW)["stale"])
        built_at(NOW - timedelta(minutes=2, seconds=1))
        self.assertTrue(totals_freshness(NOW)["stale"])

    def test_a_pass_with_nothing_to_rebuild_still_counts_as_up_to_date(self):
        built_at(NOW - timedelta(days=3))
        self.assertEqual(rebuild_recent(), 0)
        self.assertFalse(totals_freshness()["stale"])
        self.assertEqual(SummaryRun.objects.count(), 1)

    def test_the_command_records_the_time(self):
        call_command("build_summaries", stdout=mock.Mock())
        self.assertFalse(totals_freshness()["stale"])

    def test_a_failed_pass_leaves_the_old_time_so_the_dashboard_warns(self):
        org = make_org("Org A")
        user = make_user("e@a.test", Role.EMPLOYEE, org)
        now = dj_timezone.now()
        MonitoringEvent.objects.create(
            organization=org, user=user, device=make_device(user), event_id="11111111-1111-1111-1111-111111111111",
            event_type="activity_sample", captured_at=now,
            payload={"state": "active", "sample_interval_seconds": 10},
        )
        old = now - timedelta(hours=1)
        built_at(old)
        with mock.patch("analytics.summaries.rebuild_day", side_effect=RuntimeError):
            with self.assertRaises(RuntimeError):
                rebuild_recent()
        self.assertEqual(totals_freshness()["updated_at"], old)


class DurationTests(TestCase):
    def test_seconds_stay_visible_after_an_hour(self):
        self.assertEqual(duration(3599), "59m 59s")
        self.assertEqual(duration(3601), "1h 00m 01s")
        self.assertEqual(duration(7509), "2h 05m 09s")
        # Rounding up must carry into the minute and the hour, never show 60 seconds.
        self.assertEqual(duration(3599.6), "1h 00m 00s")


class DashboardNoteTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org A")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        MonitoringPolicy.objects.create(organization=cls.org, timezone="Asia/Kolkata")

    def page(self):
        self.client.force_login(self.admin)
        return self.client.get(reverse("dashboard_organization"))

    def test_never_built_warns_and_says_so(self):
        response = self.page()
        self.assertContains(response, WARNING)
        self.assertContains(response, "They have not been updated yet.")

    def test_old_totals_warn_with_the_time_in_the_organizations_zone(self):
        built_at(datetime(2026, 12, 1, 4, 30, 5, tzinfo=timezone.utc))
        response = self.page()
        self.assertContains(response, WARNING)
        self.assertContains(response, "Last updated 1 Dec, 10:00:05 IST.")

    def test_fresh_totals_show_the_time_and_no_warning(self):
        built_at(dj_timezone.now())
        response = self.page()
        self.assertNotContains(response, WARNING)
        self.assertContains(response, "Totals updated ")

    def test_every_swapped_region_exists_exactly_once(self):
        html = self.page().content.decode()
        self.assertIn('hx-select-oob="#totals-freshness,#team-performance,#top-applications"', html)
        for element in ("team-performance", "top-applications", "employee-monitoring"):
            self.assertEqual(html.count(f'id="{element}"'), 1, element)
