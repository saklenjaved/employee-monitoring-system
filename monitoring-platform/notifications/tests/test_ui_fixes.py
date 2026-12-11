"""Fixes from the UI review of the onboarding screens."""
from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from audit.models import AuditLog
from devices.models import Device
from devices.pairing import create_pairing_request, ensure_setup_window
from notifications.models import Notification
from notifications.services import notify

PASSWORD = "a-long-test-password"


class UiFixTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org, cls.other_org = make_org("Org A"), make_org("Org B")
        cls.admin = make_user("admin@a.test", Role.ADMIN, cls.org)
        cls.admin_b = make_user("admin@b.test", Role.ADMIN, cls.other_org)
        cls.employee = make_user("e@a.test", Role.EMPLOYEE, cls.org)

    def setUp(self):
        cache.clear()

    def test_opening_a_notification_marks_only_that_one_read(self):
        first = notify(self.admin, "First", "/workforce/people/")
        second = notify(self.admin, "Second", "/workforce/people/")
        self.client.force_login(self.admin)
        response = self.client.get(reverse("notification_open", args=[first.pk]))
        self.assertRedirects(response, "/workforce/people/")
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertIsNotNone(first.read_at)
        self.assertIsNone(second.read_at)

    def test_another_persons_notification_cannot_be_opened_or_marked(self):
        note = notify(self.admin, "Private", "/dashboard/")
        for user in (self.admin_b, self.employee):
            self.client.force_login(user)
            self.assertEqual(self.client.get(reverse("notification_open", args=[note.pk])).status_code, 404)
        self.assertIsNone(Notification.objects.get(pk=note.pk).read_at)

    def test_a_hidden_checklist_can_be_shown_again_and_both_are_audited(self):
        self.client.force_login(self.admin)
        page = self.client.post(reverse("hide_getting_started"), follow=True)
        self.assertContains(page, "Getting started is hidden")
        self.assertContains(page, "Show setup steps")
        page = self.client.post(reverse("show_getting_started"), follow=True)
        self.assertContains(page, "steps done")
        self.assertTrue(AuditLog.objects.filter(action="organization.checklist_shown", organization=self.org).exists())
        self.client.force_login(self.employee)
        self.assertEqual(self.client.post(reverse("show_getting_started")).status_code, 403)

    def test_a_wrong_password_is_reported_at_the_field_once(self):
        ensure_setup_window(self.employee)
        pc = {"device_name": "PC-1", "os_version": "Windows 11", "agent_version": "0.1.0"}
        request, _ = create_pairing_request(pc, self.org, self.employee)
        self.client.force_login(self.employee)
        url = reverse("pairing_approve", args=[request.pk])
        page = self.client.post(url, {"current_password": "wrong"}, follow=True)
        self.assertContains(page, f'id="approve-error-{request.pk}"')
        self.assertContains(page, 'aria-invalid="true"')
        self.assertNotContains(self.client.get(reverse("dashboard_me")), "approve-error-")

    def test_the_dashboard_does_not_say_all_clear_while_someone_has_no_connected_pc(self):
        Device.objects.create(
            organization=self.org,
            user=self.employee,
            name="PC",
            os_version="Windows 11",
            agent_version="0.1.0",
            credential_hash="hash",
            credential_expires_at=timezone.now() + timedelta(days=30),
            last_seen_at=timezone.now() - timedelta(hours=1),
        )
        self.employee.last_login = timezone.now()
        self.employee.save(update_fields=["last_login"])
        self.client.force_login(self.admin)
        page = self.client.get(reverse("dashboard_organization"))
        self.assertContains(page, "no connected PC")
        self.assertNotContains(page, "All clear")
