"""UX-148: every row of the Admin dashboard Employees table shows that employee's real PC state.

The state used to be read for the first 200 names only, so everyone after them showed "Not connected".
Everything is read from the rendered table, because that is what the Admin sees.
"""
import re
from datetime import timedelta

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_user
from analytics.services import live_employee_rows
from devices.models import Device, MonitoringStart
from devices.tests.test_not_connected_filter import make_device
from workforce.models import Team, UserTeam

ROW = re.compile(r'<td class="live-name"><a [^>]*>([^<]+)</a></td>(.*?)</tr>', re.S)


def make_employees(organization, count):
    """`count` employees named "Person 000" onwards, without password hashing so the test stays quick."""
    User.objects.bulk_create(
        User(
            email=f"p{n:03d}@{organization.pk}.test",
            full_name=f"Person {n:03d}",
            role=Role.EMPLOYEE,
            organization=organization,
        )
        for n in range(count)
    )
    return list(User.objects.filter(organization=organization, role=Role.EMPLOYEE).order_by("full_name"))


def collecting_pc(user):
    """A PC that is online, has a confirmed start and reports it is collecting."""
    now = timezone.now()
    device = make_device(user, last_seen=now)
    Device.objects.filter(pk=device.pk).update(monitoring_state="active", focus_app=f"app-of-{user.pk}.exe")
    MonitoringStart.objects.create(
        organization=user.organization,
        user=user,
        device=device,
        status=MonitoringStart.Status.CONFIRMED,
        expires_at=now + timedelta(hours=1),
        authorized_until=now + timedelta(hours=8),
    )
    return device


class OverTwoHundredEmployeesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.organization = make_org("Big Org")
        cls.admin = make_user("admin@big.test", Role.ADMIN, cls.organization)
        cls.people = make_employees(cls.organization, 202)
        # Name order: positions 200 (the last one inside the old limit), 201 and 202.
        cls.at_limit, cls.past_limit, cls.last = cls.people[199], cls.people[200], cls.people[201]
        for person in (cls.at_limit, cls.past_limit):
            collecting_pc(person)
        make_device(cls.last, last_seen=timezone.now() - timedelta(days=2))

    def rows(self, params=None):
        """{name: the row's HTML} of the Employees table."""
        self.client.force_login(self.admin)
        response = self.client.get(reverse("dashboard_organization"), params or {})
        self.assertEqual(response.status_code, 200)
        return dict(ROW.findall(response.content.decode()))

    def test_the_table_lists_every_employee(self):
        self.assertEqual(len(self.rows()), 202)

    def test_a_collecting_pc_past_the_200th_name_is_shown_as_online(self):
        rows = self.rows()
        for person in (self.at_limit, self.past_limit):
            with self.subTest(person=person.full_name):
                row = rows[person.full_name]
                self.assertNotIn("Not installed", row)
                self.assertIn("Monitoring active", row)
                self.assertIn(f"app-of-{person.pk}.exe", row)

    def test_an_offline_pc_past_the_200th_name_is_shown_as_offline_with_a_last_seen_time(self):
        row = self.rows()[self.last.full_name]
        self.assertIn("Device offline", row)
        self.assertNotIn("Not installed", row)
        self.assertNotIn(">never<", row)

    def test_an_employee_with_no_pc_still_shows_not_connected(self):
        self.assertIn("Not installed", self.rows()[self.people[0].full_name])

    def test_the_active_group_filter_keeps_monitored_people_past_the_200th_name(self):
        self.assertEqual(
            set(self.rows({"group": "active"})), {self.at_limit.full_name, self.past_limit.full_name}
        )

    def test_the_inactive_group_filter_does_not_list_a_monitored_person(self):
        rows = self.rows({"group": "inactive"})
        self.assertNotIn(self.past_limit.full_name, rows)
        self.assertEqual(len(rows), 200)

    def test_a_second_offline_pc_does_not_hide_a_collecting_one_past_the_200th_name(self):
        make_device(self.past_limit, last_seen=None)
        row = self.rows()[self.past_limit.full_name]
        self.assertIn("Monitoring active", row)
        self.assertIn(f"app-of-{self.past_limit.pk}.exe", row)

    def test_the_state_of_every_row_takes_no_extra_query_per_employee(self):
        # Without the old limit, one query per employee would make a big organization's dashboard crawl.
        with CaptureQueriesContext(connection) as few:
            live_employee_rows(self.admin, employee_ids=[self.at_limit.pk])
        with CaptureQueriesContext(connection) as many:
            self.assertEqual(len(live_employee_rows(self.admin)), 202)
        self.assertEqual(len(many), len(few))

    def test_asking_by_id_never_reaches_another_organization_or_an_unassigned_team(self):
        other = make_org("Other Org")
        outsider = make_user("admin@other.test", Role.ADMIN, other)
        manager = make_user("manager@big.test", Role.MANAGER, self.organization)
        team = Team.objects.create(organization=self.organization, name="Night shift")
        for member in (manager, self.past_limit):
            UserTeam.objects.create(organization=self.organization, team=team, user=member)
        self.assertEqual(live_employee_rows(outsider), [])
        self.assertEqual(live_employee_rows(outsider, employee_ids=[self.past_limit.pk]), [])
        self.assertEqual([row["id"] for row in live_employee_rows(manager)], [self.past_limit.pk])
        self.assertEqual(live_employee_rows(manager, employee_ids=[self.at_limit.pk]), [])

    def test_another_organizations_admin_sees_none_of_these_rows(self):
        other = make_org("Other Org")
        self.admin = make_user("admin@other.test", Role.ADMIN, other)
        self.assertEqual(self.rows(), {})
