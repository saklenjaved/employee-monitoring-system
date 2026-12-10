"""UX-365, attacked: "No data" time must be inside monitoring hours, 5 minutes or more, since the first PC,
never part of active, idle or application time, and visible only to people who may see that person.

Base data (from test_no_data): Monday to Friday, 09:00 to 18:00 UTC, 2026-11-02 is a Monday, report days
are IST (UTC+5:30), one PC registered 2026-11-01 00:00 UTC.
"""
from datetime import date, time

from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_super_admin, make_user
from analytics.no_data import no_data
from analytics.services import usage_for
from analytics.summaries import rebuild_day
from devices.models import Device
from monitoring.models import MonitoringEvent
from monitoring.services import is_within_monitoring_hours
from workforce.models import Department, Team, UserTeam

from .helpers import add_event, app, at, site
from .test_no_data import HOUR, MONDAY, NoDataBase

TUESDAY = date(2026, 11, 3)
SATURDAY = date(2026, 11, 7)


class HoursRuleTests(NoDataBase):
    """"Inside monitoring hours" is the rule the server and the agent already use to decide when to collect."""

    def overnight(self):
        self.policy.start_time, self.policy.end_time = time(22), time(6)
        self.policy.save()

    def test_overnight_hours_do_not_run_into_a_day_that_is_not_monitored(self):
        self.overnight()
        # Saturday is not monitored: Saturday 02:00 UTC is outside monitoring hours.
        self.assertFalse(is_within_monitoring_hours(self.org, at(2, day=7)))
        # IST Saturday holds only Friday 22:00 to 24:00 UTC of monitoring hours.
        result = self.gaps(start=SATURDAY, end=SATURDAY, now=at(12, day=8))
        self.assertEqual(result["seconds"], 2 * HOUR)

    def test_overnight_hours_count_the_early_morning_of_a_monitored_day(self):
        self.overnight()
        # Sunday is not monitored but Monday is: Monday 00:00 to 06:00 UTC is inside monitoring hours.
        self.assertTrue(is_within_monitoring_hours(self.org, at(2)))
        result = self.gaps(now=at(12))
        self.assertEqual(result["seconds"], 6 * HOUR)

    def test_a_gap_across_the_report_midnight_is_one_gap_of_six_minutes(self):
        # 14:00 to 23:00 UTC crosses IST midnight (18:30 UTC). No records from 18:27 to 18:33 UTC.
        self.policy.start_time, self.policy.end_time = time(14), time(23)
        self.policy.save()
        self.samples(at(14), at(18, 25))
        app(self.device, at(18, 27), seconds=120)
        app(self.device, at(18, 38), seconds=300)
        self.samples(at(18, 38), at(22, 58))
        app(self.device, at(23), seconds=120)
        result = self.gaps(now=at(12, day=3), start=MONDAY, end=TUESDAY)
        self.assertEqual(result["seconds"], 6 * 60)

    def test_a_dst_night_is_measured_in_real_time(self):
        # London leaves summer time on Sunday 2026-10-25: 00:00 to 06:00 local lasts 7 real hours.
        self.policy.timezone, self.policy.days = "Europe/London", [6]
        self.policy.start_time, self.policy.end_time = time(0), time(6)
        self.policy.save()
        Device.objects.filter(pk=self.device.pk).update(registered_at=at(0, day=1, month=10))
        night = date(2026, 10, 25)
        result = self.gaps(start=night, end=night, now=at(12, day=26, month=10))
        self.assertEqual(result["seconds"], 7 * HOUR)


class RangeTests(NoDataBase):
    def test_a_range_that_ends_in_the_future_still_counts_the_past_days(self):
        # Monday has no records at all. The Admin picks Monday to 2026-12-31 on Monday evening.
        result = self.gaps(start=MONDAY, end=date(2026, 12, 31), now=at(23))
        self.assertEqual(result["seconds"], 9 * HOUR)

    def test_the_total_adds_up_several_days(self):
        result = self.gaps(start=MONDAY, end=TUESDAY, now=at(23, day=3))
        self.assertEqual(result["seconds"], 18 * HOUR)
        self.assertEqual([p["day"] for p in result["periods"]], [TUESDAY, MONDAY])

    def test_the_last_date_of_the_calendar_does_not_break_the_page(self):
        self.client.force_login(self.employee)
        self.client.raise_request_exception = False
        response = self.client.get(reverse("dashboard_me") + "?start=9999-12-31&end=9999-12-31")
        self.assertEqual(response.status_code, 200)

    def test_the_first_date_of_the_calendar_does_not_break_the_page(self):
        self.client.force_login(self.employee)
        self.client.raise_request_exception = False
        response = self.client.get(reverse("dashboard_me") + "?start=0001-01-01&end=0001-01-01")
        self.assertEqual(response.status_code, 200)


class GapEdgeTests(NoDataBase):
    def around_a_gap(self, resume_minute, resume_second=0):
        """Records cover 09:00 to 12:00, then again from 12:<resume> to 18:00."""
        self.samples(at(9), at(12))
        app(self.device, at(12, resume_minute + 5, resume_second), seconds=300)
        self.samples(at(12, resume_minute + 5, resume_second), at(18, 5))

    def test_a_gap_of_exactly_five_minutes_is_counted(self):
        self.around_a_gap(5)
        self.assertEqual(self.gaps()["seconds"], 300)

    def test_a_gap_one_second_short_of_five_minutes_is_not_counted(self):
        self.around_a_gap(4, 59)
        self.assertEqual(self.gaps()["seconds"], 0)

    def test_records_outside_monitoring_hours_do_not_shorten_a_gap(self):
        self.samples(at(7), at(9))
        self.samples(at(10), at(18))
        self.assertEqual(self.gaps()["seconds"], HOUR)

    def test_a_website_visit_without_samples_is_not_proof_of_data(self):
        site(self.device, at(12), seconds=600)
        self.assertEqual(self.gaps()["seconds"], 9 * HOUR)

    def test_records_uploaded_late_close_the_gap(self):
        self.samples(at(9), at(12))
        self.assertEqual(self.gaps()["seconds"], 6 * HOUR)
        self.samples(at(12), at(18))
        self.assertEqual(self.gaps()["seconds"], 0)

    def test_a_deactivated_persons_gap_stops_at_their_last_record(self):
        self.samples(at(9), at(10))
        self.employee.is_active = False
        self.employee.save()
        self.assertEqual(self.gaps()["seconds"], 0)

    def test_no_data_is_not_added_to_active_idle_or_application_time(self):
        add_event(self.device, "activity_sample", at(10),
                  {"state": "active", "idle_seconds": 0, "sample_interval_seconds": 300})
        add_event(self.device, "activity_sample", at(11),
                  {"state": "idle", "idle_seconds": 400, "sample_interval_seconds": 120})
        app(self.device, at(12), seconds=60)
        rebuild_day(self.employee, MONDAY)
        before = MonitoringEvent.objects.count()
        self.client.force_login(self.employee)
        response = self.client.get(reverse("dashboard_me") + "?start=2026-11-02&end=2026-11-02")
        report = response.context["report"]
        self.assertEqual((report["active_seconds"], report["idle_seconds"], report["app_seconds"]), (300, 120, 60))
        self.assertGreater(response.context["no_data"]["seconds"], 8 * HOUR)
        self.assertEqual(MonitoringEvent.objects.count(), before)
        self.assertEqual(usage_for(self.employee, self.employee, MONDAY)["idle_seconds"], 120)


class OwnershipTests(NoDataBase):
    def test_another_organizations_pc_does_not_start_the_count(self):
        newcomer = make_user("n@a.test", Role.EMPLOYEE, self.org)
        foreign = self.make_pc(newcomer)
        Device.objects.filter(pk=foreign.pk).update(organization=make_org("Org B"))
        self.assertEqual(self.gaps(employee=newcomer), {"counted": False})

    def test_another_organizations_records_do_not_fill_the_gap(self):
        self.samples(at(9), at(18))
        MonitoringEvent.objects.update(organization=make_org("Org B"))
        self.assertEqual(self.gaps()["seconds"], 9 * HOUR)

    def test_the_pc_connected_first_starts_the_count_even_after_it_is_revoked(self):
        Device.objects.filter(pk=self.device.pk).update(registered_at=at(10), is_active=False)
        self.make_pc(self.employee, registered=at(15))
        self.assertEqual(self.gaps()["seconds"], 8 * HOUR)


class PageAccessTests(NoDataBase):
    QUERY = "?start=2026-11-02&end=2026-11-02"

    def team_manager(self, email, members):
        manager = make_user(email, Role.MANAGER, self.org)
        department = Department.objects.create(organization=self.org, name=f"D {email}")
        team = Team.objects.create(organization=self.org, department=department, name=f"T {email}")
        for user in [manager, *members]:
            UserTeam.objects.create(organization=self.org, team=team, user=user)
        return manager

    def get(self, user, name, *args, extra=""):
        self.client.force_login(user)
        return self.client.get(reverse(name, args=args) + self.QUERY + extra)

    def test_the_assigned_manager_sees_the_persons_no_data(self):
        manager = self.team_manager("m@a.test", [self.employee])
        response = self.get(manager, "dashboard_employee", self.employee.pk)
        self.assertContains(response, 'id="live-no-data"')
        self.assertContains(response, "<strong>9h 00m 00s</strong> with no data")

    def test_a_manager_of_another_team_gets_not_found(self):
        other = make_user("o@a.test", Role.EMPLOYEE, self.org)
        manager = self.team_manager("m2@a.test", [other])
        response = self.get(manager, "dashboard_employee", self.employee.pk)
        self.assertEqual(response.status_code, 404)

    def test_an_employee_cannot_open_a_colleagues_page(self):
        other = make_user("o@a.test", Role.EMPLOYEE, self.org)
        response = self.get(other, "dashboard_employee", self.employee.pk)
        self.assertIn(response.status_code, (403, 404))
        self.assertNotIn(b"with no data", response.content)

    def test_the_super_admin_gets_no_data_about_anyone(self):
        root = make_super_admin()
        response = self.get(root, "dashboard_employee", self.employee.pk)
        self.assertIn(response.status_code, (403, 404))
        self.assertNotIn(b"with no data", response.content)

    def test_an_anonymous_visitor_is_sent_to_sign_in(self):
        response = self.client.get(reverse("dashboard_employee", args=[self.employee.pk]) + self.QUERY)
        self.assertEqual(response.status_code, 302)

    def test_ids_in_the_query_do_not_change_whose_time_is_shown(self):
        other = make_user("o@a.test", Role.EMPLOYEE, self.org)
        self.make_pc(other)
        self.samples(at(9), at(18))  # the signed-in person has no gap, the colleague is 9 hours short
        extra = f"&employee_id={other.pk}&employee={other.pk}&organization_id=999"
        response = self.get(self.employee, "dashboard_me", extra=extra)
        self.assertEqual(response.context["no_data"]["seconds"], 0)
