"""A shut-down PC must read as offline within 2 minutes, and one lost heartbeat must not flap it.

The agent sends a heartbeat every 30 seconds. Times below are hand-worked from that.
"""
from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.models import Role
from accounts.tests.factories import make_org, make_user
from devices.services import connected_now_user_ids, setup_steps, sync_state
from devices.start import STATUS_OFFLINE, monitoring_status
from devices.tests.test_monitoring_start import make_device


class OnlineWindowTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.org_a = make_org("Org A")
        cls.emp_a = make_user("e@a.test", Role.EMPLOYEE, cls.org_a)

    def pc_seen(self, seconds_ago):
        self.now = timezone.now()
        return make_device(self.emp_a, last_seen=self.now - timedelta(seconds=seconds_ago))

    def assert_online(self, device, expected):
        self.assertEqual(sync_state(device, self.now) != "offline", expected)
        self.assertEqual(monitoring_status(self.emp_a, now=self.now) != STATUS_OFFLINE, expected)
        self.assertEqual(connected_now_user_ids(self.org_a, self.now).exists(), expected)

    def test_one_lost_heartbeat_keeps_the_pc_online(self):
        self.assert_online(self.pc_seen(65), True)

    def test_a_pc_silent_for_two_minutes_is_offline(self):
        self.assert_online(self.pc_seen(120), False)

    def test_setup_step_names_the_window_in_seconds(self):
        labels = [label for label, _ in setup_steps(self.emp_a)]
        self.assertIn("The agent is connected (seen in the last 90 seconds)", labels)
