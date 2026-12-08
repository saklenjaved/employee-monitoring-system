"""UX-103 attacks: the Admin dashboard count "employees with no connected PC" and the Deployment list
"Not connected now" (connection=not_connected) must hold the same people.

Intent (docs/todo.md UX-103, architecture §7/§8): an active employee is not connected when none of their
active, non-revoked PCs was seen within DEVICE_ONLINE_SECONDS (900 s). Other organizations, inactive
employees and Managers or Employees never appear. The clock is frozen so the 900 s edge is exact.
"""

import secrets
from datetime import datetime, timedelta
from datetime import timezone as dt_timezone
from unittest import mock

from django.conf import settings
from django.test import TestCase
from django.urls import reverse

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_user
from devices.models import Device

FROZEN = datetime(2026, 12, 7, 10, 0, 0, tzinfo=dt_timezone.utc)


def seen_ago(seconds):
    return FROZEN - timedelta(seconds=seconds)


def make_pc(user, last_seen, active=True, organization=None):
    return Device.objects.create(
        organization=organization or user.organization,
        user=user,
        name="Test PC",
        os_version="Windows 11",
        agent_version="0.1.0",
        credential_hash=secrets.token_hex(32),
        credential_expires_at=FROZEN + timedelta(days=30),
        last_seen_at=last_seen,
        is_active=active,
    )


class NotConnectedAttackBase(TestCase):
    def setUp(self):
        clock = mock.patch("django.utils.timezone.now", return_value=FROZEN)
        clock.start()
        self.addCleanup(clock.stop)

        self.org_a = make_org("Org A")
        self.org_b = make_org("Org B")
        self.admin_a = make_user("admin@a.test", Role.ADMIN, self.org_a, "Admin A")
        self.manager_a = make_user("manager@a.test", Role.MANAGER, self.org_a, "Manager A")
        self.admin_b = make_user("admin@b.test", Role.ADMIN, self.org_b, "Admin B")

        # Org A active employees. Hand-worked: 5 not connected, 2 connected.
        self.ann = make_user("ann@a.test", Role.EMPLOYEE, self.org_a, "Ann NoPc")  # no PC: not connected
        self.ben = make_user("ben@a.test", Role.EMPLOYEE, self.org_a, "Ben Stale")
        make_pc(self.ben, seen_ago(1500))  # seen 25 min ago: not connected
        self.cara = make_user("cara@a.test", Role.EMPLOYEE, self.org_a, "Cara Fresh")
        make_pc(self.cara, seen_ago(60))  # connected
        self.dan = make_user("dan@a.test", Role.EMPLOYEE, self.org_a, "Dan Revoked")
        make_pc(self.dan, seen_ago(60), active=False)  # revoked, seen now: not connected
        self.gus = make_user("gus@a.test", Role.EMPLOYEE, self.org_a, "Gus Mixed")
        make_pc(self.gus, seen_ago(1500))
        make_pc(self.gus, seen_ago(60))  # one fresh PC: connected
        self.hal = make_user("hal@a.test", Role.EMPLOYEE, self.org_a, "Hal StaleRevoked")
        make_pc(self.hal, seen_ago(1500))
        make_pc(self.hal, seen_ago(60), active=False)  # fresh but revoked: not connected
        self.ivy = make_user("ivy@a.test", Role.EMPLOYEE, self.org_a, "Ivy TwoStale")
        make_pc(self.ivy, seen_ago(1500))
        make_pc(self.ivy, seen_ago(3000))  # two stale PCs: not connected

        # Inactive employees: never counted, never listed.
        self.eve = make_user("eve@a.test", Role.EMPLOYEE, self.org_a, "Eve Inactive")
        User.objects.filter(pk=self.eve.pk).update(is_active=False)
        self.fay = make_user("fay@a.test", Role.EMPLOYEE, self.org_a, "Fay InactiveFresh")
        make_pc(self.fay, seen_ago(60))
        User.objects.filter(pk=self.fay.pk).update(is_active=False)

        # Other organization: never in org A's count or list.
        self.jo = make_user("jo@b.test", Role.EMPLOYEE, self.org_b, "Jo OtherOrg")
        self.kim = make_user("kim@b.test", Role.EMPLOYEE, self.org_b, "Kim OtherOrgFresh")
        make_pc(self.kim, seen_ago(60))

        self.expected_not_connected_a = {"Ann NoPc", "Ben Stale", "Dan Revoked", "Hal StaleRevoked", "Ivy TwoStale"}

    def deployment_rows(self, user, query=""):
        # "Not connected now" lives on the People list, so the count and the list are compared there.
        self.client.force_login(user)
        response = self.client.get(reverse("person_list") + query)
        self.assertEqual(response.status_code, 200)
        return [
            {"name": person.full_name, "pk": person.pk, "email": person.email}
            for person in response.context["listing"]["page"]
        ]

    def pc_rows(self, user, query=""):
        self.client.force_login(user)
        response = self.client.get(reverse("deployment") + query)
        self.assertEqual(response.status_code, 200)
        return response.context["rows"]

    def dashboard(self, user):
        self.client.force_login(user)
        response = self.client.get(reverse("dashboard_organization"))
        self.assertEqual(response.status_code, 200)
        return response

    def names(self, rows):
        return {row["name"] for row in rows}

    def people_names(self, people):
        # The dashboard's "people" are User objects, not table rows.
        return {person.full_name for person in people}


class DashboardCountMatchesListTests(NotConnectedAttackBase):
    def test_list_shows_exactly_the_five_hand_counted_people(self):
        rows = self.deployment_rows(self.admin_a, "?connection=not_connected")
        self.assertEqual(self.names(rows), self.expected_not_connected_a)

    def test_dashboard_count_is_five_and_matches_the_list(self):
        response = self.dashboard(self.admin_a)
        self.assertEqual(response.context["to_connect"]["count"], 5)
        self.assertEqual(self.people_names(response.context["to_connect"]["people"]), self.expected_not_connected_a)
        rows = self.deployment_rows(self.admin_a, "?connection=not_connected")
        self.assertEqual(len(rows), response.context["to_connect"]["count"])

    def test_the_unfiltered_list_still_has_all_seven_active_employees(self):
        rows = self.deployment_rows(self.admin_a, "?role=employee&status=active")
        self.assertEqual(
            self.names(rows),
            self.expected_not_connected_a | {"Cara Fresh", "Gus Mixed"},
        )

    def test_managers_and_admins_with_no_pc_are_not_counted(self):
        response = self.dashboard(self.admin_a)
        listed = self.people_names(response.context["to_connect"]["people"])
        self.assertNotIn("Manager A", listed)
        self.assertNotIn("Admin A", listed)
        self.assertEqual(response.context["to_connect"]["count"], 5)


class ScopeAndStatusAttackTests(NotConnectedAttackBase):
    def test_other_organization_people_are_not_in_org_a_count_or_list(self):
        response = self.dashboard(self.admin_a)
        self.assertNotIn("Jo OtherOrg", self.people_names(response.context["to_connect"]["people"]))
        rows = self.deployment_rows(self.admin_a, "?connection=not_connected")
        self.assertNotIn("Jo OtherOrg", self.names(rows))
        self.assertNotIn("Kim OtherOrgFresh", self.names(rows))

    def test_other_organization_admin_sees_only_their_own_not_connected_person(self):
        rows = self.deployment_rows(self.admin_b, "?connection=not_connected")
        self.assertEqual(self.names(rows), {"Jo OtherOrg"})

    def test_a_fresh_pc_registered_to_another_org_does_not_connect_this_employee(self):
        # Defence in depth: a device row of org B for an org A employee must not make them connected in org A.
        make_pc(self.ann, seen_ago(60), organization=self.org_b)
        response = self.dashboard(self.admin_a)
        self.assertEqual(response.context["to_connect"]["count"], 5)
        self.assertIn("Ann NoPc", self.names(self.deployment_rows(self.admin_a, "?connection=not_connected")))

    def test_inactive_employees_are_never_counted_or_listed(self):
        response = self.dashboard(self.admin_a)
        listed = self.people_names(response.context["to_connect"]["people"])
        self.assertNotIn("Eve Inactive", listed)
        self.assertNotIn("Fay InactiveFresh", listed)
        rows = self.deployment_rows(self.admin_a, "?connection=not_connected")
        self.assertNotIn("Eve Inactive", self.names(rows))
        self.assertNotIn("Fay InactiveFresh", self.names(rows))

    def test_a_revoked_fresh_pc_does_not_connect_and_the_person_is_listed(self):
        rows = self.deployment_rows(self.admin_a, "?connection=not_connected")
        self.assertIn("Dan Revoked", self.names(rows))

    def test_a_stale_pc_and_a_fresh_revoked_pc_together_stay_not_connected(self):
        rows = self.deployment_rows(self.admin_a, "?connection=not_connected")
        self.assertIn("Hal StaleRevoked", self.names(rows))

    def test_one_fresh_pc_among_stale_ones_connects_the_person(self):
        rows = self.deployment_rows(self.admin_a, "?connection=not_connected")
        self.assertNotIn("Gus Mixed", self.names(rows))
        self.assertNotIn("Cara Fresh", self.names(rows))

    def test_two_stale_pcs_are_not_connected(self):
        rows = self.deployment_rows(self.admin_a, "?connection=not_connected")
        self.assertIn("Ivy TwoStale", self.names(rows))

    def test_a_pc_that_was_never_seen_is_not_connected(self):
        never = make_user("never@a.test", Role.EMPLOYEE, self.org_a, "Nell NeverSeen")
        make_pc(never, None)
        response = self.dashboard(self.admin_a)
        self.assertEqual(response.context["to_connect"]["count"], 6)
        self.assertIn("Nell NeverSeen", self.names(self.deployment_rows(self.admin_a, "?connection=not_connected")))


class BoundaryTests(NotConnectedAttackBase):
    def test_the_online_window_is_900_seconds(self):
        self.assertEqual(settings.DEVICE_ONLINE_SECONDS, 900)

    def test_one_second_inside_the_window_is_connected(self):
        inside = make_user("inside@a.test", Role.EMPLOYEE, self.org_a, "Ola Inside")
        make_pc(inside, seen_ago(899))
        rows = self.deployment_rows(self.admin_a, "?connection=not_connected")
        self.assertNotIn("Ola Inside", self.names(rows))
        self.assertEqual(self.dashboard(self.admin_a).context["to_connect"]["count"], 5)

    def test_one_second_outside_the_window_is_not_connected(self):
        outside = make_user("outside@a.test", Role.EMPLOYEE, self.org_a, "Pat Outside")
        make_pc(outside, seen_ago(901))
        rows = self.deployment_rows(self.admin_a, "?connection=not_connected")
        self.assertIn("Pat Outside", self.names(rows))
        self.assertEqual(self.dashboard(self.admin_a).context["to_connect"]["count"], 6)

    def test_exactly_at_the_window_edge_the_count_and_the_list_agree(self):
        # The edge side is not pinned here (other code uses < and >= at this point). Both views must still agree.
        edge = make_user("edge@a.test", Role.EMPLOYEE, self.org_a, "Ed Edge")
        make_pc(edge, seen_ago(900))
        response = self.dashboard(self.admin_a)
        rows = self.deployment_rows(self.admin_a, "?connection=not_connected")
        listed = self.names(rows)
        self.assertEqual(response.context["to_connect"]["count"], len(rows))
        self.assertEqual(self.people_names(response.context["to_connect"]["people"]), listed)


class FilterCombinationAttackTests(NotConnectedAttackBase):
    def test_search_by_name_inside_the_filter_returns_only_a_not_connected_match(self):
        self.assertEqual(self.names(self.deployment_rows(self.admin_a, "?connection=not_connected&q=ben")), {"Ben Stale"})

    def test_search_for_a_connected_person_inside_the_filter_returns_nothing(self):
        self.assertEqual(self.deployment_rows(self.admin_a, "?connection=not_connected&q=cara"), [])

    def test_search_by_email_inside_the_filter(self):
        self.assertEqual(self.names(self.deployment_rows(self.admin_a, "?connection=not_connected&q=dan@a")), {"Dan Revoked"})

    def test_search_with_no_match_returns_nothing(self):
        self.assertEqual(self.deployment_rows(self.admin_a, "?connection=not_connected&q=zzzz"), [])

    def test_search_for_an_inactive_person_inside_the_filter_returns_nothing(self):
        self.assertEqual(self.deployment_rows(self.admin_a, "?connection=not_connected&q=eve"), [])

    def test_search_for_another_org_person_inside_the_filter_returns_nothing(self):
        self.assertEqual(self.deployment_rows(self.admin_a, "?connection=not_connected&q=jo"), [])


class UnknownValueAttackTests(NotConnectedAttackBase):
    def test_an_unknown_connection_value_shows_nobody_on_the_pc_table(self):
        self.assertEqual(self.pc_rows(self.admin_a, "?connection=bogus"), [])

    def test_an_upper_case_connection_value_is_ignored_on_the_people_list(self):
        # An unknown value is ignored, so the list is the full list and not the not-connected set.
        self.assertEqual(len(self.deployment_rows(self.admin_a, "?connection=NOT_CONNECTED&role=employee&status=active")), 7)

    def test_an_empty_connection_value_shows_every_active_employee(self):
        self.assertEqual(len(self.deployment_rows(self.admin_a, "?connection=&role=employee&status=active")), 7)

    def test_an_existing_stage_value_still_works_and_is_not_the_not_connected_set(self):
        rows = self.pc_rows(self.admin_a, "?connection=connected")
        self.assertNotIn("Ann NoPc", self.names(rows))


class RoleAttackTests(NotConnectedAttackBase):
    def test_a_manager_cannot_open_the_not_connected_list(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("person_list") + "?connection=not_connected")
        self.assertNotEqual(response.status_code, 200)
        self.assertNotContains(response, "Ben Stale", status_code=response.status_code)

    def test_an_employee_cannot_open_the_not_connected_list(self):
        self.client.force_login(self.ann)
        response = self.client.get(reverse("person_list") + "?connection=not_connected")
        self.assertNotEqual(response.status_code, 200)
        self.assertNotContains(response, "Ben Stale", status_code=response.status_code)

    def test_a_manager_dashboard_is_forbidden_and_shows_no_not_connected_count(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("dashboard_organization"))
        self.assertNotEqual(response.status_code, 200)
        self.assertNotContains(response, "with no connected PC", status_code=response.status_code)
        self.assertNotContains(response, "Ann NoPc", status_code=response.status_code)

    def test_an_employee_dashboard_is_forbidden_and_shows_no_not_connected_count(self):
        self.client.force_login(self.ann)
        response = self.client.get(reverse("dashboard_organization"))
        self.assertNotEqual(response.status_code, 200)
        self.assertNotContains(response, "with no connected PC", status_code=response.status_code)
        self.assertNotContains(response, "connection=not_connected", status_code=response.status_code)
