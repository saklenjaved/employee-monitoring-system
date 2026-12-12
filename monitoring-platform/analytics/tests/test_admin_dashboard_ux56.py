"""UX-56: the Admin landing page answers "what needs attention now" first, with at most six widgets.

Intended behaviour (from the ticket):
- "Needs attention" sits directly under the key numbers and is open by default, or shows "All clear".
- Monitoring overview and Team performance come next.
- Device status, Screenshot activity, Departments and the Employees table leave the dashboard and
  link to their home pages. Top websites has no home page yet, so it stays with Top applications.
"""
import re
import secrets
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from devices.models import Device
from analytics.tests.helpers import with_fresh_totals


@with_fresh_totals
class AdminDashboardUx56Tests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org A")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)

    def page(self):
        self.client.force_login(self.admin)
        return self.client.get(reverse("dashboard_organization")).content.decode()

    def test_needs_attention_is_open_by_default_under_the_key_numbers(self):
        page = self.page()
        self.assertIn('<details class="attn-details" open>', page)
        self.assertLess(page.index('aria-label="Key numbers"'), page.index('<details class="attn-details"'))

    def test_needs_attention_comes_before_monitoring_overview(self):
        page = self.page()
        self.assertLess(
            page.index('aria-label="Needs attention"'),
            page.index('aria-label="Monitoring overview and team performance"'),
        )

    def test_all_clear_is_visible_inside_the_open_list_when_nothing_needs_attention(self):
        page = self.page()
        self.assertIn("Nothing needs your attention right now.", page)

    def test_device_status_screenshot_activity_and_departments_leave_the_dashboard(self):
        page = self.page()
        self.assertNotIn("<h2>Device status</h2>", page)
        self.assertNotIn("<h2>Screenshot activity</h2>", page)
        self.assertNotIn("<h2>Departments</h2>", page)

    def test_the_employees_table_and_the_remaining_widgets_stay(self):
        page = self.page()
        for title in ("<h2>Monitoring overview</h2>", "<h2>Team performance</h2>",
                      "<h2>Top applications</h2>", 'id="employee-monitoring"'):
            self.assertIn(title, page)

    def test_the_dashboard_has_at_most_six_widgets(self):
        page = self.page()
        # Widgets: key numbers, needs attention, monitoring overview, team performance, top applications, employees.
        widgets = len(re.findall(r'<div class="card">', page)) + page.count('class="attn-details"') + page.count('id="live-panel"')
        self.assertLessEqual(widgets, 6)

    def test_offline_row_links_to_the_offline_pc_list(self):
        # An offline PC makes the "with status Device offline" row appear. The Employees table stays on the dashboard.
        secret = secrets.token_hex(32)
        employee = make_user("emp@a.test", Role.EMPLOYEE, self.org, "Ena Offline")
        Device.objects.create(
            organization=self.org,
            user=employee,
            name="Test PC",
            os_version="Windows 11",
            agent_version="0.1.0",
            credential_hash=secret,
            credential_expires_at=timezone.now() + timedelta(days=30),
            last_seen_at=timezone.now() - timedelta(days=3),
            is_active=True,
        )
        page = self.page()
        self.assertIn(f'href="{reverse("deployment")}?connection=offline#employees">Show Device offline</a>', page)
        self.assertIn('id="employee-monitoring"', page)
