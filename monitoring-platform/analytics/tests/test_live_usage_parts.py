"""Usage pages mark the figures that refresh by themselves. Each mark needs one id, or the refresh cannot match it."""
import re

from django.test import TestCase
from django.urls import reverse

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from workforce.models import Department, Team


class LivePartTests(TestCase):
    def setUp(self):
        organization = make_org("Org A")
        self.admin = make_user("a@a.test", Role.ADMIN, organization)
        self.employee = make_user("e@a.test", Role.EMPLOYEE, organization)
        department = Department.objects.create(organization=organization, name="D")
        self.team = Team.objects.create(organization=organization, department=department, name="T")

    def parts(self, user, url):
        self.client.force_login(user)
        page = self.client.get(url).content.decode()
        marked = re.findall(r"<\w+[^>]*\sdata-live[\s>=][^>]*>|<\w+[^>]*\sdata-live>", page)
        ids = [re.search(r'\sid="([^"]+)"', tag).group(1) for tag in marked]
        self.assertEqual(len(ids), len(set(ids)))
        for name in ids:
            self.assertEqual(page.count(f'id="{name}"'), 1, name)
        return set(ids)

    def test_admin_view_of_one_person(self):
        url = reverse("dashboard_employee", args=[self.employee.pk])
        self.assertEqual(self.parts(self.admin, url), {
            "live-stats", "live-split", "live-active", "live-no-data", "live-timeline",
            "live-count-screenshots", "live-count-timeline", "live-count-attendance",
            "panel-screenshots", "panel-attendance", "panel-apps",
        })

    def test_the_employees_own_dashboard(self):
        self.assertEqual(self.parts(self.employee, reverse("dashboard_me")), {"live-stats", "live-apps", "live-websites", "live-no-data"})

    def test_a_team_page(self):
        url = reverse("dashboard_team", args=[self.team.pk])
        self.assertEqual(self.parts(self.admin, url), {"live-stats", "live-people", "live-apps", "live-websites"})
