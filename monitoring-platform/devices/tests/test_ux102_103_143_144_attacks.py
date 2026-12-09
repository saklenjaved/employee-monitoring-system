"""Adversarial tests for UX-102, UX-103, UX-143 and UX-144.

Requirements (from docs/todo.md Fix text):
- UX-102: the dashboard "devices with status Connection failed" count and the Deployment "Connection failed" list hold the
  same PCs (including a person's older second PC and Manager/Admin PCs). Only an Admin may open the list.
- UX-103: the dashboard "no connected PC" count and the Deployment "Not connected now" list hold the same people,
  per organization only. Inactive people are not counted.
- UX-143: a failed PC's row names the next step in the Action cell with a link to the Admin installer.
- UX-144: a PC that reported an error reads "PC reported an error" on the Person page and on Deployment.
"""
import re
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_user
from devices.models import Device
from devices.tests.test_not_connected_filter import make_device

# DEVICE_ONLINE_SECONDS in config/settings.py is 15 minutes.
ONLINE_WINDOW = timedelta(minutes=15)


def set_error(device, code="sync_failed"):
    Device.objects.filter(pk=device.pk).update(last_error_code=code)


def set_name(device, name):
    Device.objects.filter(pk=device.pk).update(name=name)


class Base(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a = make_org("Org A")
        cls.org_b = make_org("Org B")
        cls.admin_a = make_user("admin@a.test", Role.ADMIN, cls.org_a, "Ada Admin")
        cls.manager_a = make_user("manager@a.test", Role.MANAGER, cls.org_a, "Mo Manager")
        cls.employee_a = make_user("emp@a.test", Role.EMPLOYEE, cls.org_a, "Eve Employee")
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.org_b, "Bo Admin")
        cls.employee_b = make_user("emp@b.test", Role.EMPLOYEE, cls.org_b, "Zed Outsider")

    def deployment(self, user, **params):
        self.client.force_login(user)
        if params.get("connection") == "not_connected":
            # "Not connected now" is a filter on the People list, not on the Deployment PC table.
            return self.client.get(reverse("person_list"), params)
        return self.client.get(reverse("deployment"), params)

    def listed_names(self, response):
        if "listing" in response.context:
            return sorted(person.full_name for person in response.context["listing"]["page"])
        return sorted(row["name"] for row in response.context["rows"])

    def listed_pcs(self, response):
        return sorted(row["device_name"] for row in response.context["rows"])

    def dashboard_count(self, user, key, **params):
        self.client.force_login(user)
        response = self.client.get(reverse("dashboard_organization"), params)
        return response.context["command"]["devices"][key]


class ErrorListRoleTests(Base):
    def setUp(self):
        broken = make_device(self.employee_a, last_seen=timezone.now())
        set_name(broken, "ERROR-PC-A")
        set_error(broken)

    def test_manager_cannot_open_the_error_list(self):
        response = self.deployment(self.manager_a, connection="failed")
        self.assertNotEqual(response.status_code, 200)
        self.assertNotContains(response, "ERROR-PC-A", status_code=response.status_code)
        self.assertNotContains(response, "Eve Employee", status_code=response.status_code)

    def test_employee_cannot_open_the_error_list(self):
        response = self.deployment(self.employee_a, connection="failed")
        self.assertNotEqual(response.status_code, 200)
        self.assertNotContains(response, "ERROR-PC-A", status_code=response.status_code)

    def test_anonymous_visitor_gets_no_error_list(self):
        response = self.client.get(reverse("deployment"), {"connection": "failed"})
        self.assertNotEqual(response.status_code, 200)
        self.assertNotContains(response, "ERROR-PC-A", status_code=response.status_code)

    def test_admin_of_other_org_sees_no_error_pc_of_org_a(self):
        response = self.deployment(self.admin_b, connection="failed")
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "ERROR-PC-A", status_code=response.status_code)
        self.assertEqual(response.context["rows"], [])


class NotConnectedRoleTests(Base):
    def test_manager_cannot_open_the_not_connected_list(self):
        response = self.deployment(self.manager_a, connection="not_connected")
        self.assertNotEqual(response.status_code, 200)
        self.assertNotContains(response, "Eve Employee", status_code=response.status_code)

    def test_employee_cannot_open_the_not_connected_list(self):
        response = self.deployment(self.employee_a, connection="not_connected")
        self.assertNotEqual(response.status_code, 200)
        self.assertNotContains(response, "Eve Employee", status_code=response.status_code)

    def test_dashboard_count_is_not_visible_to_a_manager(self):
        self.client.force_login(self.manager_a)
        response = self.client.get(reverse("dashboard_organization"))
        self.assertNotContains(response, "with no connected PC", status_code=response.status_code)


class ClientOrganizationIdTests(Base):
    def setUp(self):
        make_user("amy@a.test", Role.EMPLOYEE, self.org_a, "Amy Alone")
        make_user("ned@b.test", Role.EMPLOYEE, self.org_b, "Ned Unlinked")
        mine = make_device(self.employee_a, last_seen=timezone.now())
        set_name(mine, "ORG-A-PC")
        set_error(mine)
        theirs = make_device(self.employee_b, last_seen=timezone.now())
        set_name(theirs, "ORG-B-PC")
        set_error(theirs)

    def test_organization_id_in_the_query_is_ignored_for_the_error_list(self):
        response = self.deployment(self.admin_a, connection="failed", organization_id=self.org_b.pk)
        self.assertEqual(self.listed_pcs(response), ["ORG-A-PC"])
        self.assertNotContains(response, "ORG-B-PC")

    def test_organization_id_in_the_query_is_ignored_for_the_not_connected_list(self):
        # Org A's own unconnected person is listed. Org B's unconnected person never is.
        response = self.deployment(self.admin_a, connection="not_connected", organization_id=self.org_b.pk)
        self.assertEqual(self.listed_names(response), ["Amy Alone"])
        self.assertNotContains(response, "Ned Unlinked")

    def test_organization_id_in_the_query_is_ignored_for_the_dashboard_count(self):
        self.assertEqual(self.dashboard_count(self.admin_a, "with_errors", organization_id=self.org_b.pk), 1)


class CountAndListTests(Base):
    def test_not_connected_count_and_list_hold_the_same_active_employees(self):
        # Expected by hand: Eve (base fixture, no PC), E1 no PC, E2 only an old PC and E5 only a revoked PC
        # are not connected.
        # E3 has a fresh PC, E4 is inactive, the Manager is not an Employee.
        e1 = make_user("e1@a.test", Role.EMPLOYEE, self.org_a, "Nina Nopc")
        e2 = make_user("e2@a.test", Role.EMPLOYEE, self.org_a, "Oscar Oldpc")
        e3 = make_user("e3@a.test", Role.EMPLOYEE, self.org_a, "Pia Fresh")
        e4 = make_user("e4@a.test", Role.EMPLOYEE, self.org_a, "Quinn Inactive")
        e5 = make_user("e5@a.test", Role.EMPLOYEE, self.org_a, "Ruth Revoked")
        make_device(e2, last_seen=timezone.now() - timedelta(days=2))
        make_device(e3, last_seen=timezone.now())
        make_device(e5, last_seen=timezone.now(), active=False)
        make_device(e4, last_seen=None)
        User.objects.filter(pk=e4.pk).update(is_active=False)

        response = self.deployment(self.admin_a, connection="not_connected")
        expected = sorted(["Eve Employee", "Nina Nopc", "Oscar Oldpc", "Ruth Revoked"])
        self.assertEqual(self.listed_names(response), expected)
        self.assertEqual(self.dashboard_count(self.admin_a, "with_errors"), 0)
        self.client.force_login(self.admin_a)
        dashboard = self.client.get(reverse("dashboard_organization"))
        self.assertEqual(dashboard.context["to_connect"]["count"], len(expected))

    def test_a_second_fresh_pc_makes_the_person_connected(self):
        person = make_user("two@a.test", Role.EMPLOYEE, self.org_a, "Sam Twopcs")
        make_device(person, last_seen=timezone.now() - timedelta(days=3))
        make_device(person, last_seen=timezone.now())
        response = self.deployment(self.admin_a, connection="not_connected")
        self.assertNotIn("Sam Twopcs", self.listed_names(response))

    def test_last_seen_just_inside_the_window_is_connected(self):
        person = make_user("edge-in@a.test", Role.EMPLOYEE, self.org_a, "Tess Inside")
        make_device(person, last_seen=timezone.now() - ONLINE_WINDOW + timedelta(seconds=5))
        response = self.deployment(self.admin_a, connection="not_connected")
        self.assertNotIn("Tess Inside", self.listed_names(response))

    def test_last_seen_just_outside_the_window_is_not_connected(self):
        person = make_user("edge-out@a.test", Role.EMPLOYEE, self.org_a, "Ugo Outside")
        make_device(person, last_seen=timezone.now() - ONLINE_WINDOW - timedelta(seconds=5))
        response = self.deployment(self.admin_a, connection="not_connected")
        self.assertIn("Ugo Outside", self.listed_names(response))

    def test_error_pcs_of_inactive_person_are_counted_and_listed_the_same_way(self):
        # Open question for the owner: should an inactive person's error PC count at all? This test only
        # requires the count and the list to agree.
        gone = make_user("gone@a.test", Role.EMPLOYEE, self.org_a, "Vic Gone")
        pc = make_device(gone, last_seen=timezone.now())
        set_name(pc, "GONE-ERROR-PC")
        set_error(pc)
        User.objects.filter(pk=gone.pk).update(is_active=False)
        count = self.dashboard_count(self.admin_a, "with_errors")
        response = self.deployment(self.admin_a, connection="failed")
        self.assertEqual(count, len(response.context["rows"]))


class ActionCellTests(Base):
    def setUp(self):
        pc = make_device(self.employee_a, last_seen=timezone.now())
        set_name(pc, "ZARA-LAPTOP")
        set_error(pc)

    def row_html(self, response, name):
        html = response.content.decode()
        rows = re.findall(r"<tr\b.*?</tr>", html, flags=re.S)
        matches = [row for row in rows if name in row]
        self.assertEqual(len(matches), 1, f"expected one row for {name}")
        return matches[0]

    def test_failed_row_action_cell_links_to_the_admin_installer(self):
        response = self.deployment(self.admin_a, connection="failed")
        row = self.row_html(response, "ZARA-LAPTOP")
        action = re.search(r'data-label="Action">(.*?)</td>', row, flags=re.S)
        self.assertIsNotNone(action)
        self.assertIn(reverse("deployment_installer"), action.group(1))
        self.assertIn("Reinstall WinAgent", action.group(1))

    def test_monitoring_cell_of_a_failed_row_holds_no_next_step(self):
        response = self.deployment(self.admin_a, connection="failed")
        row = self.row_html(response, "ZARA-LAPTOP")
        monitoring = re.search(r'data-label="Monitoring">(.*?)</td>', row, flags=re.S)
        self.assertIsNotNone(monitoring)
        self.assertNotIn("Reinstall WinAgent", monitoring.group(1))
        self.assertNotIn("check the PC with IT", monitoring.group(1))


class PersonPageErrorWordingTests(Base):
    def test_error_on_offline_pc_reads_pc_reported_an_error_on_person_page(self):
        person = make_user("off@a.test", Role.EMPLOYEE, self.org_a, "Walt Offline")
        pc = make_device(person, last_seen=timezone.now() - timedelta(days=2))
        set_error(pc)
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("dashboard_employee", args=[person.pk]))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "PC reported an error")
        self.assertNotContains(response, "PC online")

    def test_error_on_offline_pc_is_also_the_deployment_connection_failed_row(self):
        person = make_user("both@a.test", Role.EMPLOYEE, self.org_a, "Xena Both")
        pc = make_device(person, last_seen=timezone.now() - timedelta(days=2))
        set_name(pc, "BOTH-PC")
        set_error(pc)
        response = self.deployment(self.admin_a, connection="failed")
        self.assertIn("BOTH-PC", [row["device_name"] for row in response.context["rows"]])
        self.assertEqual(response.context["rows"][0]["stage"], "failed")

    def test_cleared_error_reads_pc_online_again(self):
        person = make_user("clear@a.test", Role.EMPLOYEE, self.org_a, "Zoe Cleared")
        pc = make_device(person, last_seen=timezone.now())
        set_error(pc)
        set_error(pc, code="")
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("dashboard_employee", args=[person.pk]))
        self.assertNotContains(response, "PC reported an error")
        self.assertContains(response, "PC online")

    def test_admin_cannot_open_person_page_of_other_org_employee(self):
        self.client.force_login(self.admin_a)
        response = self.client.get(reverse("dashboard_employee", args=[self.employee_b.pk]))
        self.assertIn(response.status_code, (403, 404))
        self.assertNotContains(response, "Zed Outsider", status_code=response.status_code)


class HostileNameTests(Base):
    def test_pc_name_from_the_agent_is_escaped_on_the_error_list(self):
        # The PC name comes from the agent, so it is untrusted text and must not become markup.
        pc = make_device(self.employee_a, last_seen=timezone.now())
        set_name(pc, "<img src=x onerror=alert(1)>")
        set_error(pc)
        response = self.deployment(self.admin_a, connection="failed")
        self.assertNotContains(response, "<img src=x onerror=alert(1)>")
        self.assertContains(response, "&lt;img src=x onerror=alert(1)&gt;")
