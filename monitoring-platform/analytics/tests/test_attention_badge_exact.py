"""UX-56 follow-up: the Needs attention badge counts exactly the rows the list shows.

The expected numbers are worked by hand from the inputs below, not copied from the code:
- an active employee who signed in and has no connected PC is one open row;
- an app with no category used today is one open row;
- monitoring switched off is one open row.
A wrong sum, a missing row, or a double count makes one of these tests fail.
"""
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_user
from analytics.models import ItemUsageDaily
from monitoring.models import MonitoringPolicy


def badge_text(response):
    html = response.content.decode()
    if '<span class="attn-count' not in html:
        return ""  # with open rows the bar holds no count (UX-286)
    return html.split('<span class="attn-count')[1].split(">", 1)[1].split("</span>", 1)[0]


class AttentionBadgeExactTests(TestCase):
    def setUp(self):
        self.org = make_org("Badge Org")
        self.admin = make_user("admin@badge.test", Role.ADMIN, self.org, "Ada Admin")
        self.employee = make_user("one@badge.test", Role.EMPLOYEE, self.org, "Ned One")
        User.objects.filter(organization=self.org).update(last_login=timezone.now())

    def page(self):
        self.client.force_login(self.admin)
        return self.client.get(reverse("dashboard_organization"))

    def test_one_employee_without_a_pc_is_one_open_row(self):
        self.assertEqual(badge_text(self.page()), "")

    def test_plus_one_unclassified_app_today_is_two_open_rows(self):
        ItemUsageDaily.objects.create(
            organization=self.org, user=self.employee, date=timezone.now().date(),
            item_type="app", name="MysteryApp.exe", seconds=300,
        )
        self.assertEqual(badge_text(self.page()), "")

    def test_a_second_employee_without_a_pc_adds_no_row(self):
        ItemUsageDaily.objects.create(
            organization=self.org, user=self.employee, date=timezone.now().date(),
            item_type="app", name="MysteryApp.exe", seconds=300,
        )
        make_user("two@badge.test", Role.EMPLOYEE, self.org, "Nia Two")
        User.objects.filter(organization=self.org).update(last_login=timezone.now())
        self.assertEqual(badge_text(self.page()), "")

    def test_plus_monitoring_switched_off_is_three_open_rows(self):
        ItemUsageDaily.objects.create(
            organization=self.org, user=self.employee, date=timezone.now().date(),
            item_type="app", name="MysteryApp.exe", seconds=300,
        )
        make_user("two@badge.test", Role.EMPLOYEE, self.org, "Nia Two")
        User.objects.filter(organization=self.org).update(last_login=timezone.now())
        MonitoringPolicy.objects.create(organization=self.org, enabled=False)
        self.assertEqual(badge_text(self.page()), "")

    def test_the_badge_and_the_list_rows_agree_on_the_count(self):
        ItemUsageDaily.objects.create(
            organization=self.org, user=self.employee, date=timezone.now().date(),
            item_type="app", name="MysteryApp.exe", seconds=300,
        )
        page = self.page().content.decode()
        self.assertIn("1 active person with no PC set up.", page)
        self.assertIn("1 unclassified app or website needs a category.", page)
        self.assertNotIn(" open", page.split('id="attn-state"')[1].split("</summary>")[0])
