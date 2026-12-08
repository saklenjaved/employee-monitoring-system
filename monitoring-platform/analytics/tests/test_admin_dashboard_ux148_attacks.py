"""UX-148 attacks: the Admin dashboard Employees table far past the 200th name.

Positions below are 1-based places in name order, in an organization of 450 employees. Expected values are
worked out by hand from the ticket: every row shows that employee's own PC state, and the group views list
exactly the people in that group.
"""
import csv
import io
import re
from datetime import datetime, timedelta, timezone as dt_timezone

from django.db import connection
from django.test import TestCase
from django.test.utils import CaptureQueriesContext
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_membership, make_org, make_super_admin, make_user
from analytics.services import live_employee_rows
from audit.models import AuditLog
from devices.models import Device, MonitoringStart
from devices.tests.test_not_connected_filter import make_device
from workforce.models import Team, UserTeam

TOTAL = 450
ROW = re.compile(r'<td class="live-name"><a href="/dashboard/employees/(\d+)/">[^<]*</a></td>(.*?)</tr>', re.S)
CELL = re.compile(r'<td[^>]*data-label="([^"]+)"[^>]*>(.*?)</td>', re.S)


def bulk_employees(organization, count, prefix="Person"):
    """`count` employees in name order, made without password hashing so the tests stay quick."""
    User.objects.bulk_create(
        User(
            email=f"{prefix.lower()}{n:04d}@{organization.pk}.test",
            full_name=f"{prefix} {n:04d}",
            role=Role.EMPLOYEE,
            organization=organization,
        )
        for n in range(1, count + 1)
    )
    return list(User.objects.filter(organization=organization, full_name__startswith=f"{prefix} ").order_by("full_name"))


def pc(user, *, seen="now", state="", start=None, error="", app="", title="", organization=None, active=True):
    """One PC for `user`. `start` is "confirmed", "pending" or None."""
    now = timezone.now()
    device = make_device(user, last_seen=now if seen == "now" else seen, active=active)
    organization = organization or user.organization
    Device.objects.filter(pk=device.pk).update(
        organization=organization, monitoring_state=state, last_error_code=error, focus_app=app, focus_title=title
    )
    if start:
        MonitoringStart.objects.create(
            organization=organization,
            user=user,
            device=device,
            status=MonitoringStart.Status.CONFIRMED if start == "confirmed" else MonitoringStart.Status.PENDING,
            expires_at=now + timedelta(hours=1),
            authorized_until=now + timedelta(hours=8) if start == "confirmed" else None,
        )
    return device


def collecting(user, app="work.exe", **kwargs):
    return pc(user, state="active", start="confirmed", app=app, **kwargs)


def text_of(html):
    return " ".join(re.sub(r"<[^>]+>", " ", html).split())


class FarPastTwoHundredTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.organization = make_org("Huge Org")
        cls.admin = make_user("admin@huge.test", Role.ADMIN, cls.organization)
        cls.people = bulk_employees(cls.organization, TOTAL)
        at = cls.at = lambda position: cls.people[position - 1]

        collecting(at(201), app="first-past.exe")
        pc(at(202), state="paused_hours", start="confirmed", app="paused.exe")
        pc(at(203), error="upload_failed")
        pc(at(204))  # installed, no start
        pc(at(205), start="pending")
        # Last seen 15 January 03:30 UTC, which is 09:00 in India. Its old focus must not be shown.
        pc(
            at(206),
            seen=datetime(2026, 1, 15, 3, 30, tzinfo=dt_timezone.utc),
            state="active",
            start="confirmed",
            app="stale-secret.exe",
            title="Stale private title",
        )
        collecting(at(207), app="revoked-secret.exe", active=False)
        collecting(at(401), app="third-page.exe")
        collecting(at(450), app="very-last.exe")

        # Position 210 has a PC, but it belongs to another organization (the person also works there).
        cls.other = make_org("Rival Org")
        collecting(at(210), app="rival-secret.exe", organization=cls.other)
        rival_people = bulk_employees(cls.other, 3, prefix="Rival")
        collecting(rival_people[0], app="rival-own.exe")

    def get(self, params=None, url="dashboard_organization"):
        self.client.force_login(self.admin)
        response = self.client.get(reverse(url), params or {})
        self.assertEqual(response.status_code, 200)
        return response.content.decode()

    def table(self, params=None):
        """{employee pk: {column: visible text}} of the Employees table."""
        return {
            int(pk): {label: text_of(cell) for label, cell in CELL.findall(rest)}
            for pk, rest in ROW.findall(self.get(params))
        }

    def pks(self, *positions):
        return {self.at(position).pk for position in positions}

    def test_all_450_rows_are_listed_once(self):
        found = [int(pk) for pk, _ in ROW.findall(self.get())]
        self.assertEqual(len(found), TOTAL)
        self.assertEqual(set(found), {person.pk for person in self.people})

    def test_each_monitoring_state_past_the_200th_name_is_the_persons_own(self):
        table = self.table()
        expected = {
            201: ("Monitoring active", "Online", "first-past.exe"),
            202: ("Monitoring paused", "Online", "paused.exe"),
            203: ("Error", "Online", "—"),
            204: ("Installed – Pending approval", "Online", "—"),
            205: ("Starting monitoring", "Online", "—"),
            206: ("Connection lost", "Offline", "—"),
            207: ("Not connected", "Not connected", "—"),
            208: ("Not connected", "Not connected", "—"),
            401: ("Monitoring active", "Online", "third-page.exe"),
            450: ("Monitoring active", "Online", "very-last.exe"),
        }
        for position, (monitoring, agent, window) in expected.items():
            with self.subTest(position=position):
                row = table[self.at(position).pk]
                self.assertEqual((row["Monitoring"], row["Agent"], row["Current window"]), (monitoring, agent, window))

    def test_last_seen_past_the_200th_name_is_the_real_time_of_that_pc(self):
        table = self.table()
        self.assertEqual(table[self.at(206).pk]["Last seen"], "15 Jan, 09:00")
        self.assertEqual(table[self.at(208).pk]["Last seen"], "never")

    def test_an_offline_or_revoked_pc_past_the_200th_name_leaks_no_old_window(self):
        body = self.get()
        for secret in ("stale-secret.exe", "Stale private title", "revoked-secret.exe"):
            with self.subTest(secret=secret):
                self.assertNotIn(secret, body)

    def test_another_organizations_pc_never_fills_a_row_past_the_200th_name(self):
        body = self.get()
        self.assertNotIn("rival-secret.exe", body)
        self.assertNotIn("rival-own.exe", body)
        self.assertNotIn("Rival 0001", body)
        row = self.table()[self.at(210).pk]
        self.assertEqual((row["Monitoring"], row["Agent"], row["Last seen"]), ("Not connected", "Not connected", "never"))

    def test_active_group_is_exactly_the_three_collecting_people(self):
        self.assertEqual(set(self.table({"group": "active"})), self.pks(201, 401, 450))

    def test_paused_group_is_exactly_the_paused_person_past_the_200th_name(self):
        self.assertEqual(set(self.table({"group": "paused"})), self.pks(202))

    def test_inactive_group_is_everyone_else(self):
        found = set(self.table({"group": "inactive"}))
        self.assertEqual(found, {person.pk for person in self.people} - self.pks(201, 202, 401, 450))

    def test_an_unknown_group_or_a_sent_organization_id_changes_nothing(self):
        self.assertEqual(len(self.table({"group": "everything"})), TOTAL)
        self.assertEqual(
            set(self.table({"group": "active", "organization_id": self.other.pk})), self.pks(201, 401, 450)
        )

    def test_the_monitoring_active_tile_matches_the_active_group(self):
        panel = text_of(self.get(url="dashboard_live"))
        self.assertIn("Monitoring active 3 of 450 active employees", panel)
        self.assertEqual(len(self.table({"group": "active"})), 3)

    def test_the_export_agrees_with_the_table_past_the_200th_name_and_audits_the_count_only(self):
        body = self.get(url="dashboard_organization_export")
        statuses = {row["Employee"]: row["Agent status"] for row in csv.DictReader(io.StringIO(body))}
        self.assertEqual(len(statuses), TOTAL)
        self.assertEqual(statuses["Person 0201"], "monitoring_active")
        self.assertEqual(statuses["Person 0450"], "monitoring_active")
        self.assertEqual(statuses["Person 0210"], "not_connected")
        entry = AuditLog.objects.get(action="monitoring_status.exported")
        self.assertEqual((entry.organization, entry.detail), (self.organization, "450 employees"))

    def test_other_roles_get_no_rows_and_no_export(self):
        team = Team.objects.create(organization=self.organization, name="Late team")
        manager = make_user("manager@huge.test", Role.MANAGER, self.organization)
        for member in (manager, self.at(201)):
            UserTeam.objects.create(organization=self.organization, team=team, user=member)
        make_membership(self.at(201))  # activated, so the sign-in holds and the role check answers
        for viewer in (manager, self.at(201), make_super_admin()):
            self.client.force_login(viewer)
            for url in ("dashboard_organization", "dashboard_live", "dashboard_organization_export"):
                with self.subTest(role=viewer.role, url=url):
                    response = self.client.get(reverse(url), {"group": "active"})
                    self.assertEqual(response.status_code, 403)
                    self.assertNotIn(b"Person 0450", response.content)
                    self.assertNotIn(b"very-last.exe", response.content)
        self.assertFalse(AuditLog.objects.filter(action="monitoring_status.exported").exists())

    def test_a_signed_out_visitor_is_sent_to_sign_in_with_no_rows(self):
        response = self.client.get(reverse("dashboard_organization"), {"group": "active"})
        self.assertEqual(response.status_code, 302)
        self.assertNotIn(b"Person 0450", response.content)

    def test_two_people_with_the_same_name_past_the_200th_keep_their_own_state(self):
        User.objects.filter(pk__in=self.pks(300, 301)).update(full_name="Person 0300")
        collecting(self.at(301), app="twin.exe")
        table = self.table()
        self.assertEqual(table[self.at(300).pk]["Monitoring"], "Not connected")
        self.assertEqual(table[self.at(301).pk]["Current window"], "twin.exe")

    def test_a_deactivated_employee_ahead_in_name_order_does_not_shift_anyone_out(self):
        User.objects.filter(pk__in=self.pks(1, 2, 3)).update(is_active=False)
        table = self.table()
        self.assertEqual(len(table), TOTAL)
        self.assertEqual(table[self.at(450).pk]["Monitoring"], "Monitoring active")

    def test_the_whole_page_takes_no_extra_query_per_extra_employee(self):
        self.get()
        with CaptureQueriesContext(connection) as before:
            self.get()
        for person in bulk_employees(self.organization, 30, prefix="Zed"):
            collecting(person)
        with CaptureQueriesContext(connection) as after:
            self.get()
        self.assertEqual(len(after), len(before))


class NoHigherCapTests(TestCase):
    def test_the_1200th_employee_still_has_their_real_state(self):
        organization = make_org("Very Big Org")
        admin = make_user("admin@verybig.test", Role.ADMIN, organization)
        people = bulk_employees(organization, 1200)
        collecting(people[-1], app="far-end.exe")
        rows = {row["id"]: row for row in live_employee_rows(admin)}
        self.assertEqual(len(rows), 1200)
        last = rows[people[-1].pk]
        self.assertEqual((last["monitoring"], last["focus_app"]), ("monitoring_active", "far-end.exe"))
