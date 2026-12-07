"""UX-88: People is the one list of people, so it shows each Employee's monitoring state, when their PC
was last seen and today's productive share, with a link to their monitoring page.
"""
import re
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from accounts.tests.factories import make_org, make_user
from analytics.models import ItemUsageDaily
from analytics.services import people_monitoring
from analytics.tests.helpers import make_device
from monitoring.services import report_zone
from productivity.models import Category, ClassificationRule, ItemType


def row_of(html, name):
    """The table row holding this person's name, with runs of white space collapsed."""
    for row in re.findall(r"<tr[^>]*>.*?</tr>", html, re.S):
        if f">{name}</a>" in row:
            return re.sub(r"\s+", " ", row)
    raise AssertionError(f"no row for {name}")


def today():
    return timezone.now().astimezone(report_zone()).date()


def use(user, name, seconds, date=None):
    ItemUsageDaily.objects.create(
        organization=user.organization, user=user, date=date or today(),
        item_type=ItemType.APP, name=name, seconds=seconds,
    )


class PeopleMonitoringColumnTests(TestCase):
    def setUp(self):
        self.org = make_org("Org A")
        self.admin = make_user("admin@a.test", Role.ADMIN, self.org, "Ada Admin")
        self.manager = make_user("boss@a.test", Role.MANAGER, self.org, "Mia Manager")
        self.employee = make_user("erin@a.test", Role.EMPLOYEE, self.org, "Erin One")
        ClassificationRule.objects.create(
            organization=self.org, item_type=ItemType.APP, pattern="code.exe", category=Category.PRODUCTIVE
        )

    def page(self, query=""):
        self.client.force_login(self.admin)
        return self.client.get(reverse("person_list") + query).content.decode()

    def test_an_employee_without_a_pc_reads_not_connected_never_and_a_dash(self):
        row = row_of(self.page(), "Erin One")
        self.assertIn("Not connected", row)
        self.assertIn(">never<", row.replace("> never <", ">never<"))
        self.assertRegex(row, r'data-label="Productive today"[^>]*>\s*-\s*<')

    def test_productive_share_of_today_is_shown(self):
        use(self.employee, "code.exe", 300)
        use(self.employee, "other.exe", 100)
        self.assertIn("75%", row_of(self.page(), "Erin One"))

    def test_yesterdays_usage_is_not_counted_as_today(self):
        use(self.employee, "code.exe", 300, today() - timedelta(days=1))
        self.assertNotIn("100%", row_of(self.page(), "Erin One"))

    def test_a_pc_shows_its_last_seen_time_and_a_state_other_than_not_connected(self):
        device = make_device(self.employee)
        device.last_seen_at = timezone.now()
        device.save(update_fields=["last_seen_at"])
        row = row_of(self.page(), "Erin One")
        self.assertNotIn("Not connected", row)
        self.assertNotIn("never", row)
        self.assertIn(device.last_seen_at.astimezone(report_zone()).strftime("%H:%M"), row)

    def test_the_row_links_to_that_employees_monitoring_page(self):
        self.assertIn(f'href="{reverse("dashboard_employee", args=[self.employee.pk])}"', row_of(self.page(), "Erin One"))

    def test_a_manager_row_has_no_monitoring_figures_or_link(self):
        row = row_of(self.page(), "Mia Manager")
        self.assertNotIn("Not connected", row)
        self.assertNotIn("/dashboard/employees/", row)

    def test_the_state_matches_the_admin_dashboard(self):
        device = make_device(self.employee)
        device.last_seen_at = timezone.now() - timedelta(days=3)
        device.save(update_fields=["last_seen_at"])
        self.client.force_login(self.admin)
        dashboard = self.client.get(reverse("dashboard_organization")).context["monitoring_rows"]
        expected = dashboard[0]["live"]["monitoring"]
        self.assertEqual(people_monitoring(self.admin, [self.employee])[self.employee.pk]["monitoring"], expected)

    def test_another_organizations_person_gets_no_figures(self):
        other = make_org("Org B")
        stranger = make_user("s@b.test", Role.EMPLOYEE, other, "Sam Stranger")
        use(stranger, "code.exe", 300)
        self.assertEqual(people_monitoring(self.admin, [stranger]), {})
        self.assertNotIn("Sam Stranger", self.page())

    def test_only_an_admin_gets_figures(self):
        self.assertEqual(people_monitoring(self.manager, [self.employee]), {})
        self.assertEqual(people_monitoring(self.employee, [self.employee]), {})

    def test_the_second_page_of_the_list_still_has_figures(self):
        for number in range(30):
            make_user(f"p{number}@a.test", Role.EMPLOYEE, self.org, f"Zed {number:02d}")
        User.objects.filter(pk=self.employee.pk).update(full_name="Zzz Last")
        use(self.employee, "code.exe", 60)
        self.assertIn("100%", row_of(self.page("?page=2"), "Zzz Last"))

    def test_queries_do_not_grow_with_the_number_of_people(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        self.client.force_login(self.admin)

        def count():
            with CaptureQueriesContext(connection) as queries:
                self.client.get(reverse("person_list"))
            return len(queries)

        before = count()
        for number in range(8):
            person = make_user(f"q{number}@a.test", Role.EMPLOYEE, self.org, f"Quinn {number}")
            make_device(person)
        self.assertLessEqual(count(), before + 4)  # a first PC adds the device-status lookups, not one per person

    def test_records_kept_under_another_organization_are_not_shown(self):
        # A person who moved in from another organization: the old PC and usage stay with the old one.
        other = make_org("Org B")
        device = make_device(self.employee)
        device.organization = other
        device.last_seen_at = timezone.now()
        device.save(update_fields=["organization", "last_seen_at"])
        ItemUsageDaily.objects.create(
            organization=other, user=self.employee, date=today(), item_type=ItemType.APP, name="code.exe", seconds=300
        )
        row = row_of(self.page(), "Erin One")
        self.assertIn("Not connected", row)
        self.assertIn("never", row)
        self.assertNotIn("100%", row)

    def test_the_page_says_which_time_zone_last_seen_uses_and_names_each_link(self):
        page = self.page()
        self.assertRegex(page, r"Last seen times are in \w+")
        self.assertIn('aria-label="View monitoring for Erin One"', page)
