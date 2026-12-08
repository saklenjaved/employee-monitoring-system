"""The employee monitoring page states this person's own monitoring and account state (A22).

It used to show the organization's setting as "Monitoring on" for someone with no PC, and
"Deactivated" for someone who had not activated their account yet.
"""
import re

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.services import open_invitation
from accounts.tests.factories import make_org, make_user
from analytics.services import people_monitoring
from analytics.tests.helpers import make_device
from monitoring.models import MonitoringPolicy
from workforce.models import Team, UserTeam


def header(html):
    """The pills under the person's name, as plain words."""
    block = html.split('<div class="pills">')[1].split('<div class="actions">')[0]
    return " ".join(re.sub(r"<[^>]+>", " ", block).split())


class EmployeePageStateTests(TestCase):
    def setUp(self):
        self.org = make_org("Org A")
        self.admin = make_user("admin@a.test", Role.ADMIN, self.org, "Ada Admin")
        self.employee = make_user("erin@a.test", Role.EMPLOYEE, self.org, "Erin One")

    def get(self, name="dashboard_employee", person=None, viewer=None):
        self.client.force_login(viewer or self.admin)
        return self.client.get(reverse(name, args=[(person or self.employee).pk])).content.decode()

    def connect(self):
        device = make_device(self.employee)
        device.last_seen_at = timezone.now()
        device.save(update_fields=["last_seen_at"])
        return device

    def test_a_person_with_no_pc_is_never_said_to_be_monitored(self):
        page = self.get()
        self.assertNotIn("Monitoring on", page)
        self.assertNotIn("Monitoring active", page)
        self.assertNotRegex(page, r"<dt>Monitoring</dt>\s*<dd>\s*(<[^>]+>)?\s*On\s*<")
        self.assertRegex(page, r"<dt>Monitoring</dt>\s*<dd>\s*<span class=\"muted\">Not connected</span>")

    def test_a_connected_pc_shows_the_same_state_as_the_people_list(self):
        self.connect()
        state = people_monitoring(self.admin, [self.employee])[self.employee.pk]["monitoring"]
        self.assertEqual(state, "ready_to_start")
        self.assertIn("Installed – Pending approval", header(self.get()))
        self.assertIn("Installed – Pending approval", self.get("dashboard_employee_live"))

    def test_the_organization_switch_is_named_as_the_organizations(self):
        MonitoringPolicy.objects.create(organization=self.org, enabled=False)
        self.assertIn("Monitoring off for the organization", header(self.get()))

    def test_nothing_is_said_about_the_switch_when_it_is_on(self):
        self.assertNotIn("for the organization", header(self.get()))

    def test_a_person_who_has_not_activated_yet_is_pending_not_deactivated(self):
        person, _, _ = open_invitation(self.admin, self.org, "wait@a.test", "Wait Person", Role.EMPLOYEE)
        page = self.get(person=person)
        self.assertIn("Pending activation", header(page))
        self.assertNotIn("Deactivated", page)
        self.assertRegex(page, r"<dt>Account</dt>\s*<dd>\s*Pending activation\s*<")

    def test_a_deactivated_person_still_reads_deactivated(self):
        User.objects.filter(pk=self.employee.pk).update(is_active=False)
        page = self.get()
        self.assertIn("Deactivated", header(page))
        self.assertNotIn("Pending activation", page)

    def test_an_active_person_reads_active(self):
        self.assertTrue(header(self.get()).endswith("Active"))

    def test_a_manager_sees_the_state_of_a_team_member(self):
        manager = make_user("boss@a.test", Role.MANAGER, self.org, "Mia Manager")
        team = Team.objects.create(organization=self.org, name="Support")
        for person in (manager, self.employee):
            UserTeam.objects.create(organization=self.org, team=team, user=person)
        self.connect()
        self.assertIn("Installed – Pending approval", header(self.get(viewer=manager)))

    def test_another_organizations_admin_gets_nothing(self):
        other = make_org("Org B")
        stranger = make_user("admin@b.test", Role.ADMIN, other)
        self.client.force_login(stranger)
        for name in ("dashboard_employee", "dashboard_employee_live"):
            self.assertEqual(self.client.get(reverse(name, args=[self.employee.pk])).status_code, 404)
