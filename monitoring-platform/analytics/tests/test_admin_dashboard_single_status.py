"""UX-49: the Admin dashboard shows monitoring status in one place per object (Employees table, Team performance)."""
import re
from datetime import timedelta

from django.utils import timezone as dj_timezone

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from analytics.tests.helpers import make_device
from analytics.tests.test_dashboards import DashboardTestCase
from devices.models import MonitoringStart


class SingleStatusHomeTests(DashboardTestCase):
    def setUp(self):
        now = dj_timezone.now()
        device = make_device(self.e1, "pc-e1")
        device.last_seen_at = now
        device.monitoring_state = "active"
        device.save()
        MonitoringStart.objects.create(
            organization=self.org_a, user=self.e1, device=device, status="confirmed",
            expires_at=now + timedelta(hours=1), confirmed_at=now, authorized_until=now + timedelta(hours=1),
        )

    def page(self, **query):
        return self.get(self.admin_a, "dashboard_organization", **query)

    def test_removed_section_leaves_no_markup_text_or_styles(self):
        html = self.page().content.decode()
        for leftover in ("Monitoring status", "monitoring-status", "status-title", "actively monitored",
                         "None monitored", "ms-table", "ms-pill", "ms-head"):
            self.assertNotIn(leftover, html)

    def test_each_person_has_one_dashboard_link_in_one_table(self):
        html = self.page().content.decode()
        for name in ("Erin One", "Eli Two", "Eve Three", "Ed Four"):
            self.assertEqual(len(re.findall(r">\s*%s\s*<" % name, html)), 1, name)

    def test_each_team_is_listed_once_with_its_monitored_count(self):
        html = self.page().content.decode()
        for team in ("Support", "Sales"):
            self.assertEqual(len(re.findall(r'<td class="team-name"><a [^>]*>%s</a>' % team, html)), 1)
        # The count sits in the same table row as its team: Support has Erin monitored and Eli not; Sales has nobody.
        for team, count in (("Support", "1 / 2"), ("Sales", "0 / 1")):
            row = r'<td class="team-name"><a [^>]*>%s</a>(?:(?!</tr>).)*?%s' % (team, re.escape(count))
            self.assertEqual(len(re.findall(row, html, re.DOTALL)), 1, team)

    def test_employees_table_still_has_the_monitoring_column_and_state(self):
        html = self.page().content.decode()
        self.assertIn('<th scope="col">Monitoring</th>', html)
        self.assertEqual(html.count(">Monitoring active</span>"), 1)  # the status pill, only Erin

    def test_group_filter_still_works_without_the_removed_section(self):
        active = self.page(group="active")
        self.assertContains(active, "Erin One")
        self.assertNotContains(active, "Eli Two")
        inactive = self.page(group="inactive")
        self.assertNotContains(inactive, "Erin One")
        self.assertContains(inactive, "Eve Three")

    def test_other_organization_never_appears(self):
        page = self.page()
        for secret in ("Bea Secret", "e@b.test", "Other"):
            self.assertNotContains(page, secret)

    def test_other_admin_sees_only_own_people(self):
        page = self.get(self.admin_b, "dashboard_organization")
        self.assertContains(page, "Bea Secret")
        for name in ("Erin One", "Eli Two", "Support"):
            self.assertNotContains(page, name)

    def test_non_admins_still_cannot_open_the_page(self):
        for user in (self.manager1, self.e1, self.super_admin):
            self.assertEqual(self.get(user, "dashboard_organization").status_code, 403, user.email)

    def test_empty_organization_renders_with_empty_states_and_no_status_section(self):
        org = make_org("Empty Org")
        admin = make_user("admin@empty.test", Role.ADMIN, org)
        page = self.get(admin, "dashboard_organization")
        self.assertEqual(page.status_code, 200)
        self.assertContains(page, "No employees yet")
        self.assertContains(page, "No teams yet")
        self.assertNotContains(page, "Monitoring status")
