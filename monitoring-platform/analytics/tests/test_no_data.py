"""UX-365: time in monitoring hours with no records is shown as "No data".

The organization monitors Monday to Friday, 09:00 to 18:00 UTC. 2026-11-02 is a Monday. Report days are IST
(UTC+5:30), so Monday's window shows there as 14:30 to 23:30.
"""
from datetime import date, time, timedelta

from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics.no_data import no_data
from devices.models import Device
from monitoring.models import MonitoringPolicy
from workforce.models import Department, Team

from .helpers import add_event, app, at, make_device

MONDAY = date(2026, 11, 2)
HOUR = 3600


class NoDataBase(TestCase):
    def setUp(self):
        self.org = make_org("Org A")
        self.policy = MonitoringPolicy.objects.create(
            organization=self.org, days=[0, 1, 2, 3, 4], start_time=time(9), end_time=time(18), timezone="UTC"
        )
        self.employee = make_user("e@a.test", Role.EMPLOYEE, self.org)
        self.device = self.make_pc(self.employee)

    def make_pc(self, user, registered=at(0, day=1)):
        device = make_device(user)
        Device.objects.filter(pk=device.pk).update(registered_at=registered)
        return device

    def samples(self, start, end, device=None):
        """One activity sample every 5 minutes, each covering the 300 s before it, so start..end is covered."""
        moment = start + timedelta(minutes=5)
        while moment <= end:
            add_event(device or self.device, "activity_sample", moment,
                      {"state": "idle", "idle_seconds": 400, "sample_interval_seconds": 300})
            moment += timedelta(minutes=5)

    def gaps(self, now=at(23), start=MONDAY, end=MONDAY, employee=None):
        return no_data(employee or self.employee, start, end, now=now)


class CalculationTests(NoDataBase):
    def test_a_sleep_in_the_middle_of_the_day(self):
        self.samples(at(9), at(12))
        self.samples(at(13), at(18))
        result = self.gaps()
        self.assertEqual(result["seconds"], HOUR)
        self.assertEqual([(p["start"], p["end"]) for p in result["periods"]], [("17:30", "18:30")])

    def test_shut_down_for_the_rest_of_the_day_counts_to_the_end_of_monitoring_hours(self):
        self.samples(at(9), at(15))
        self.assertEqual(self.gaps()["seconds"], 3 * HOUR)

    def test_the_time_before_the_pc_started_counts_and_the_newest_period_is_first(self):
        self.samples(at(10), at(17))
        result = self.gaps()
        self.assertEqual(result["seconds"], 2 * HOUR)
        self.assertEqual([p["start"] for p in result["periods"]], ["22:30", "14:30"])

    def test_idle_time_and_application_samples_both_count_as_data(self):
        self.samples(at(9), at(17, 50))
        app(self.device, at(18), seconds=600)
        self.assertEqual(self.gaps()["seconds"], 0)

    def test_a_gap_shorter_than_five_minutes_is_not_counted(self):
        self.samples(at(9), at(12))
        self.samples(at(12, 4), at(17, 59))
        self.assertEqual(self.gaps()["periods"], [])

    def test_nothing_is_counted_for_the_future_or_for_records_still_waiting_to_upload(self):
        # Upload every 60 s and a 30 s sample: the last 3 minutes are not judged yet.
        self.samples(at(9), at(11))
        self.assertEqual(self.gaps(now=at(11, 7))["seconds"], 0)  # 4 minutes are judged: too short
        self.assertEqual(self.gaps(now=at(12, 3))["seconds"], HOUR)

    def test_days_that_are_not_monitored_have_no_gap(self):
        sunday = date(2026, 11, 1)
        self.assertEqual(self.gaps(start=sunday, end=sunday)["seconds"], 0)

    def test_time_before_the_pc_was_connected_is_not_a_gap(self):
        Device.objects.filter(pk=self.device.pk).update(registered_at=at(16))
        self.assertEqual(self.gaps()["seconds"], 2 * HOUR)

    def test_without_a_pc_or_with_monitoring_off_nothing_is_counted(self):
        other = make_user("n@a.test", Role.EMPLOYEE, self.org)
        self.assertEqual(self.gaps(employee=other), {"counted": False})
        self.policy.enabled = False
        self.policy.save()
        self.assertEqual(self.gaps(), {"counted": False})

    def test_a_revoked_pc_does_not_collect_gaps_for_ever(self):
        self.samples(at(9), at(10))
        self.samples(at(11), at(12))
        Device.objects.filter(pk=self.device.pk).update(is_active=False)
        self.assertEqual(self.gaps()["seconds"], HOUR)

    def test_a_revoked_pc_that_never_sent_anything_has_no_gap(self):
        Device.objects.filter(pk=self.device.pk).update(is_active=False)
        self.assertEqual(self.gaps()["seconds"], 0)

    def test_two_pcs_together_cover_the_day(self):
        second = self.make_pc(self.employee)
        self.samples(at(9), at(12))
        self.samples(at(12), at(18), device=second)
        self.assertEqual(self.gaps()["seconds"], 0)

    def test_another_persons_records_do_not_fill_the_gap(self):
        other = make_user("o@a.test", Role.EMPLOYEE, self.org)
        self.samples(at(9), at(18), device=self.make_pc(other))
        self.assertEqual(self.gaps()["seconds"], 9 * HOUR)

    def test_a_long_range_counts_only_the_latest_31_days_and_lists_20_periods(self):
        Device.objects.filter(pk=self.device.pk).update(registered_at=at(0, day=1, month=9))
        result = self.gaps(start=date(2026, 9, 1), end=date(2026, 11, 30), now=at(23, day=30))
        self.assertTrue(result["shortened"])
        self.assertEqual(len(result["periods"]), 20)
        self.assertGreater(result["total_periods"], 20)

    def test_hours_that_cross_midnight(self):
        self.policy.start_time, self.policy.end_time = time(22), time(2)
        self.policy.save()
        result = self.gaps(now=at(12, day=3), start=date(2026, 11, 3), end=date(2026, 11, 3))
        self.assertEqual(result["seconds"], 4 * HOUR)  # Monday 22:00 to Tuesday 02:00 UTC is Tuesday in IST

    def test_opening_a_page_saves_no_policy(self):
        self.policy.delete()
        self.gaps()
        self.assertFalse(MonitoringPolicy.objects.exists())


class PageTests(NoDataBase):
    def url(self, name, *args):
        return reverse(name, args=args) + "?start=2026-11-02&end=2026-11-02"

    def setUp(self):
        super().setUp()
        self.samples(at(9), at(12))
        self.samples(at(13), at(18))

    def test_the_admin_and_the_employee_see_the_same_gap(self):
        admin = make_user("a@a.test", Role.ADMIN, self.org)
        for user, url in ((admin, self.url("dashboard_employee", self.employee.pk)),
                          (self.employee, self.url("dashboard_me"))):
            self.client.force_login(user)
            page = self.client.get(url)
            self.assertContains(page, "<strong>1h 00m 00s</strong> with no data")
            self.assertContains(page, '<td data-label="From">17:30</td><td data-label="To">18:30</td>')

    def test_other_organizations_and_unassigned_managers_see_nothing(self):
        outsider = make_user("b@b.test", Role.ADMIN, make_org("Org B"))
        manager = make_user("m@a.test", Role.MANAGER, self.org)
        department = Department.objects.create(organization=self.org, name="D")
        Team.objects.create(organization=self.org, department=department, name="T")  # nobody assigned
        for user in (outsider, manager):
            self.client.force_login(user)
            self.assertEqual(self.client.get(self.url("dashboard_employee", self.employee.pk)).status_code, 404)

    def card(self, start, end):
        self.client.force_login(self.employee)
        return self.client.get(reverse("dashboard_me") + f"?start={start}&end={end}")

    def test_a_day_that_is_not_monitored_does_not_claim_to_be_complete(self):
        page = self.card("2026-11-01", "2026-11-01")  # a Sunday
        self.assertContains(page, "There is no monitoring time to check")
        self.assertNotContains(page, "with no data in monitoring hours")

    def test_a_fully_recorded_day_lists_no_causes(self):
        self.samples(at(12), at(13))
        page = self.card("2026-11-02", "2026-11-02")
        self.assertContains(page, "No gaps of 5 minutes or more")
        self.assertNotContains(page, "may have been asleep")
        self.assertNotContains(page, "Counted from")

    def test_a_range_from_before_the_first_pc_says_where_counting_starts(self):
        self.assertContains(self.card("2026-10-01", "2026-11-02"), "Counted from 1 Nov 2026")

    def test_a_person_without_a_pc_is_told_why_nothing_is_counted(self):
        other = make_user("n@a.test", Role.EMPLOYEE, self.org)
        self.client.force_login(other)
        self.assertContains(self.client.get(self.url("dashboard_me")), "Not counted: no PC has been connected")

class PeriodTextTests(NoDataBase):
    def test_a_gap_over_midnight_is_one_period_that_says_the_day_it_ended(self):
        self.policy.start_time, self.policy.end_time = time(14), time(23)
        self.policy.save()
        result = self.gaps(now=at(23, day=3), end=date(2026, 11, 3))
        first = result["periods"][-1]
        self.assertEqual((first["start"], first["end"]), ("19:30", "04:30 (3 Nov)"))

