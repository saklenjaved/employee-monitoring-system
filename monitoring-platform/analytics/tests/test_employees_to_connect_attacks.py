"""UX-103 attacks on the count itself: analytics.services.employees_to_connect.

Intent: the count is exact even when the dashboard lists only the first 25 names, it is only for an Admin,
and it follows the same person set as the Deployment list.
"""

import secrets
from datetime import datetime, timedelta
from datetime import timezone as dt_timezone
from unittest import mock

from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_super_admin, make_user
from analytics.services import EMPLOYEES_TO_CONNECT_LIMIT, employees_to_connect
from devices.models import Device

FROZEN = datetime(2026, 12, 7, 10, 0, 0, tzinfo=dt_timezone.utc)


def make_pc(user, last_seen):
    return Device.objects.create(
        organization=user.organization,
        user=user,
        name="Test PC",
        os_version="Windows 11",
        agent_version="0.1.0",
        credential_hash=secrets.token_hex(32),
        credential_expires_at=FROZEN + timedelta(days=30),
        last_seen_at=last_seen,
        is_active=True,
    )


class EmployeesToConnectAttackTests(TestCase):
    def setUp(self):
        clock = mock.patch("django.utils.timezone.now", return_value=FROZEN)
        clock.start()
        self.addCleanup(clock.stop)
        self.org = make_org("Org A")
        self.admin = make_user("admin@a.test", Role.ADMIN, self.org, "Admin A")
        self.manager = make_user("manager@a.test", Role.MANAGER, self.org, "Manager A")
        self.super_admin = make_super_admin()

    def add_people_without_pc(self, how_many, prefix="Nopc"):
        return [
            make_user(f"{prefix}{n}@a.test", Role.EMPLOYEE, self.org, f"{prefix} {n:02d}")
            for n in range(how_many)
        ]

    def test_count_is_exact_above_the_display_limit_and_the_list_is_capped(self):
        # Hand-worked: 27 employees with no PC. The count must be 27, the names list stops at the limit.
        self.assertEqual(EMPLOYEES_TO_CONNECT_LIMIT, 25)
        self.add_people_without_pc(27)
        result = employees_to_connect(self.admin)
        self.assertEqual(result["count"], 27)
        self.assertEqual(len(result["people"]), 25)

    def test_the_people_list_filter_holds_every_person_the_count_includes(self):
        self.add_people_without_pc(27)
        self.client.force_login(self.admin)
        response = self.client.get(reverse("person_list") + "?connection=not_connected")
        self.assertEqual(response.context["listing"]["page"].paginator.count, 27)

    def test_count_drops_when_a_stale_pc_becomes_fresh(self):
        person = make_user("late@a.test", Role.EMPLOYEE, self.org, "Late Person")
        make_pc(person, FROZEN - timedelta(seconds=1500))
        self.assertEqual(employees_to_connect(self.admin)["count"], 1)
        Device.objects.filter(user=person).update(last_seen_at=FROZEN - timedelta(seconds=10))
        self.assertEqual(employees_to_connect(self.admin)["count"], 0)

    def test_count_rises_when_a_fresh_pc_goes_stale(self):
        person = make_user("gone@a.test", Role.EMPLOYEE, self.org, "Gone Quiet")
        make_pc(person, FROZEN - timedelta(seconds=10))
        self.assertEqual(employees_to_connect(self.admin)["count"], 0)
        Device.objects.filter(user=person).update(last_seen_at=FROZEN - timedelta(seconds=901))
        self.assertEqual(employees_to_connect(self.admin)["count"], 1)

    def test_manager_gets_no_count_from_the_service(self):
        self.add_people_without_pc(3)
        self.assertIsNone(employees_to_connect(self.manager))

    def test_employee_gets_no_count_from_the_service(self):
        person = make_user("solo@a.test", Role.EMPLOYEE, self.org, "Solo")
        self.assertIsNone(employees_to_connect(person))

    def test_super_admin_gets_no_count_from_the_service(self):
        self.assertIsNone(employees_to_connect(self.super_admin))

    def test_manager_dashboard_has_no_count_in_the_page(self):
        self.add_people_without_pc(3)
        self.client.force_login(self.manager)
        response = self.client.get(reverse("dashboard_organization"))
        self.assertNotEqual(response.status_code, 200)
        self.assertNotContains(response, "with no connected PC", status_code=response.status_code)
