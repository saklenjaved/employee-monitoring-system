"""UX-143 and UX-144: a PC with an agent error reads the same on the Deployment page and the Person page,
and the next step sits in the Action cell, not under the Monitoring column.

Expected values are worked from the tickets: the Person page must not say "PC online" for a PC that reported an
error, and the error list's row must say the next step once, in the Action cell.
"""
from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from devices.models import Device
from devices.services import sync_status
from devices.tests.test_error_pc_list import broken_pc
from devices.tests.test_not_connected_filter import make_device

NEXT_STEP = "on this PC, or check the PC with IT."


class ErrorStateOnBothPagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org = make_org("Org A")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.broken = make_user("zara@a.test", Role.EMPLOYEE, cls.org, "Zara Broken")
        cls.fine = make_user("ivan@a.test", Role.EMPLOYEE, cls.org, "Ivan Fine")
        broken_pc(cls.broken, "ZARA-LAPTOP")
        make_device(cls.fine, last_seen=timezone.now())

    def person_page(self):
        self.client.force_login(self.admin)
        return self.client.get(reverse("dashboard_employee", args=[self.broken.pk]))

    def test_the_person_page_says_error_not_online_for_a_broken_pc(self):
        page = self.person_page()
        self.assertContains(page, "PC reported an error")
        self.assertNotContains(page, "PC online")

    def test_the_person_page_still_says_online_for_a_healthy_pc(self):
        self.client.force_login(self.admin)
        page = self.client.get(reverse("dashboard_employee", args=[self.fine.pk]))
        self.assertContains(page, "PC online")
        self.assertNotContains(page, "PC reported an error")

    def test_the_error_flag_comes_from_the_pc_record_even_when_the_pc_is_offline(self):
        # A PC that reported an error and then went quiet is still in error. Deployment shows it as failed too.
        Device.objects.filter(user=self.broken).update(last_seen_at=timezone.now() - timedelta(days=3))
        state = sync_status(self.broken)
        self.assertTrue(state["error"])
        self.assertEqual(state["state"], "offline")

    def test_the_error_flag_is_false_for_a_healthy_pc(self):
        self.assertFalse(sync_status(self.fine)["error"])

    def test_the_next_step_is_said_once_and_only_in_the_action_cell(self):
        self.client.force_login(self.admin)
        page = self.client.get(reverse("deployment"), {"connection": "failed"}).content.decode()
        self.assertEqual(page.count(NEXT_STEP), 1)
        self.assertIn('<a href="%s">Reinstall WinAgent</a>' % reverse("deployment_installer"), page)
        monitoring_cell_start = page.index('<td data-label="Monitoring">')
        action_start = page.index(NEXT_STEP)
        self.assertGreater(action_start, monitoring_cell_start)
        self.assertNotIn("Fix on the PC", page)

    def test_the_action_cell_has_its_column_label_for_the_narrow_stacked_layout(self):
        # UX-146: on narrow screens each cell prints its column name, so the Action text is not off-screen.
        self.client.force_login(self.admin)
        page = self.client.get(reverse("deployment"), {"connection": "failed"}).content.decode()
        self.assertIn('<td data-label="Action">', page)
        self.assertIn('<td data-label="Person">', page)
        self.assertIn("@media (max-width: 640px)", page)
        self.assertIn(".dep-table { min-width: 0; }", page)

    def test_a_healthy_row_does_not_show_the_error_next_step(self):
        self.client.force_login(self.admin)
        page = self.client.get(reverse("deployment"), {"q": "ivan"}).content.decode()
        self.assertIn("Ivan Fine", page)
        self.assertNotIn(NEXT_STEP, page)
