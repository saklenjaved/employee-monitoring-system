"""The Admin dashboard People table shows each person's active time to the second, not their application time."""
import re

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics.models import ActivityDaily
from analytics.services import report_zone


class ActiveTimeColumnTests(TestCase):
    def setUp(self):
        self.organization = make_org("Org A")
        self.admin = make_user("a@a.test", Role.ADMIN, self.organization)
        self.person = make_user("e@a.test", Role.EMPLOYEE, self.organization)
        self.client.force_login(self.admin)

    def worked(self, user, active, idle):
        today = timezone.now().astimezone(report_zone()).date()
        ActivityDaily.objects.create(organization=user.organization, user=user, date=today,
                                     active_seconds=active, idle_seconds=idle)

    def cells(self):
        page = self.client.get(reverse("dashboard_organization")).content.decode()
        return re.findall(r'data-label="Active time">([^<]*)</td>', page)

    def test_hours_minutes_and_seconds_without_idle_time(self):
        self.worked(self.person, active=3 * 3600 + 5 * 60 + 9, idle=600)
        self.assertEqual(self.cells(), ["3h 05m 09s"])

    def test_nothing_recorded_reads_zero(self):
        self.assertEqual(self.cells(), ["0s"])

    def test_another_organizations_time_is_not_shown(self):
        other = make_user("e@b.test", Role.EMPLOYEE, make_org("Org B"))
        self.worked(other, active=999, idle=0)
        self.assertEqual(self.cells(), ["0s"])
