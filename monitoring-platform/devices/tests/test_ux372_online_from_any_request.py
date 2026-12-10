"""UX-372: a PC is online while its agent reaches the server, whatever the browser does."""

from datetime import timedelta

from django.conf import settings
from django.test import Client
from django.urls import reverse
from django.utils import timezone

from accounts.models import EndReason, Membership, MembershipStatus
from devices.models import Device

from .test_agent_api import CONFIG_URL, AgentApiTestCase

EVENTS_URL = "/api/agent/v1/events/batch/"


class OnlineFromAnyAgentRequestTests(AgentApiTestCase):
    def setUp(self):
        super().setUp()
        data = self.register()
        self.device = Device.objects.get(pk=data["device_id"])
        self.authenticate(data["credential"])
        self.make_stale()

    def make_stale(self):
        # Longer than the online window, shorter than an old agent's 300 s heartbeat.
        self.old = timezone.now() - timedelta(seconds=settings.DEVICE_ONLINE_SECONDS + 60)
        Device.objects.filter(pk=self.device.pk).update(last_seen_at=self.old)

    def fresh(self):
        return Device.objects.get(pk=self.device.pk)

    def assert_not_seen(self, response, status):
        self.assertEqual(response.status_code, status, response.content)
        self.assertEqual(self.fresh().last_seen_at, self.old)

    def test_reading_the_rules_keeps_the_pc_online_between_heartbeats(self):
        self.assertFalse(self.fresh().is_online)
        self.assertEqual(self.api.get(CONFIG_URL).status_code, 200)
        self.assertTrue(self.fresh().is_online)

    def test_a_rejected_body_still_proves_the_pc_is_there(self):
        self.assertEqual(self.api.post(EVENTS_URL, {"events": "nonsense"}, format="json").status_code, 400)
        self.assertTrue(self.fresh().is_online)

    def test_it_changes_nothing_else_about_the_pc(self):
        Device.objects.filter(pk=self.device.pk).update(
            monitoring_state="paused_hours", focus_app="code.exe", focus_title="main.py", queue_depth=7
        )
        self.api.get(CONFIG_URL)
        device = self.fresh()
        self.assertEqual(
            (device.monitoring_state, device.focus_app, device.focus_title, device.queue_depth),
            ("paused_hours", "code.exe", "main.py", 7),
        )

    def test_another_pc_is_not_marked(self):
        other = self.register(self.emp_b)
        self.api.get(CONFIG_URL)
        self.assertIsNone(Device.objects.get(pk=other["device_id"]).last_seen_at)

    def test_a_wrong_credential_marks_nothing(self):
        self.authenticate("not-the-credential")
        self.assert_not_seen(self.api.get(CONFIG_URL), 401)

    def test_a_revoked_pc_stays_offline(self):
        Device.objects.filter(pk=self.device.pk).update(is_active=False)
        self.assert_not_seen(self.api.get(CONFIG_URL), 401)

    def test_an_expired_credential_marks_nothing(self):
        Device.objects.filter(pk=self.device.pk).update(credential_expires_at=timezone.now())
        self.assert_not_seen(self.api.get(CONFIG_URL), 401)

    def test_a_removed_person_marks_nothing(self):
        Membership.objects.filter(pk=self.device.membership_id).update(status=MembershipStatus.ENDED, end_reason=EndReason.REMOVED)
        self.assert_not_seen(self.api.get(CONFIG_URL), 401)

    def test_a_disabled_organization_marks_nothing(self):
        self.org_a.is_active = False
        self.org_a.save()
        self.assert_not_seen(self.api.get(CONFIG_URL), 403)

    def test_the_employee_dashboard_tab_does_not_count_for_the_pc(self):
        # Opening, refreshing or closing the web page has no part in the PC's status.
        browser = Client()
        browser.force_login(self.emp_a)
        self.assert_not_seen(browser.get(reverse("dashboard"), follow=True), 200)

    def test_a_silent_pc_goes_offline_after_the_window(self):
        self.api.get(CONFIG_URL)
        silent_since = timezone.now() - timedelta(seconds=settings.DEVICE_ONLINE_SECONDS + 1)
        Device.objects.filter(pk=self.device.pk).update(last_seen_at=silent_since)
        self.assertFalse(self.fresh().is_online)
