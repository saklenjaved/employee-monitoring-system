"""A shut-down PC must show as offline within 1 to 2 minutes, one lost heartbeat must not mark it offline,
and the heartbeat rate the agent now uses must stay inside the server's limit."""
from datetime import datetime, timedelta, timezone as dt_timezone
from unittest import mock

from accounts.models import EndReason, Membership, MembershipStatus
from devices import services
from devices.models import Device
from devices.start import monitoring_status, request_start
from devices.tests.test_agent_api import CONFIG_URL, HEARTBEAT_URL, AgentApiTestCase, heartbeat_body
from devices.throttles import AgentCallThrottle

# Monday 2026-11-02, 10:00 IST.
NOON = datetime(2026, 11, 2, 4, 30, tzinfo=dt_timezone.utc)


def at(seconds):
    """Hold the server clock `seconds` after NOON."""
    return mock.patch("django.utils.timezone.now", return_value=NOON + timedelta(seconds=seconds))


class OnlineWindowTests(AgentApiTestCase):
    def setUp(self):
        super().setUp()
        with at(0):
            data = self.register()
        self.authenticate(data["credential"])
        self.device = Device.objects.get(pk=data["device_id"])

    def beat(self, seconds, **body):
        with at(seconds):
            response = self.api.post(HEARTBEAT_URL, heartbeat_body(**body), format="json")
        self.assertEqual(response.status_code, 200, response.content)
        return response.json()

    def every_view_of_the_pc(self, seconds):
        """What each place that says "online" answers for this one PC, `seconds` after NOON."""
        with at(seconds):
            device = Device.objects.get(pk=self.device.pk)
            org = self.org_a
            return {
                "is_online": device.is_online,
                "connection_state": services.connection_state(self.emp_a) == "connected",
                "sync_state": services.sync_state(device) != "offline",
                "connected_now": self.emp_a.pk in [row["user_id"] for row in services.connected_now_user_ids(org)],
                "online_devices": services.online_devices(org).filter(pk=device.pk).exists(),
                "not_offline": not services.offline_devices(org).filter(pk=device.pk).exists(),
                "people_list": services.people_setup_states(org, [self.emp_a])[self.emp_a.pk] == "Connected",
            }

    def test_one_lost_heartbeat_keeps_the_pc_online_everywhere(self):
        self.beat(0)
        # The heartbeat at 30 s is lost. The next one is due at 60 s and may be a few seconds late.
        views = self.every_view_of_the_pc(65)
        self.assertEqual(views, dict.fromkeys(views, True))

    def test_a_shut_down_pc_is_offline_everywhere_two_minutes_after_its_last_heartbeat(self):
        self.beat(0)
        views = self.every_view_of_the_pc(120)
        self.assertEqual(views, dict.fromkeys(views, False))

    def test_exactly_ninety_seconds_is_online_and_ninety_one_is_not(self):
        self.beat(0)
        self.assertEqual(set(self.every_view_of_the_pc(90).values()), {True})
        self.assertEqual(set(self.every_view_of_the_pc(91).values()), {False})

    def start_monitoring(self):
        """A confirmed start, with the agent reporting that it collects."""
        self.beat(0, monitoring_state="awaiting_start")
        with at(1):
            start, reason = request_start(self.emp_a, actor=self.admin_a)
        self.assertIsNone(reason)
        self.beat(2, monitoring_start_id=str(start.id))

    def test_a_collecting_pc_stays_active_between_thirty_second_heartbeats(self):
        self.start_monitoring()
        with at(2 + 31):
            self.assertEqual(monitoring_status(self.emp_a), "monitoring_active")

    def test_an_installed_agent_with_the_old_300_second_heartbeat_is_not_shown_offline_while_on(self):
        """Installed agents send a heartbeat every 300 s but read the policy every 60 s, until installed again."""
        self.start_monitoring()
        for second in range(62, 300, 60):
            with at(second):
                self.assertEqual(self.api.get(CONFIG_URL).status_code, 200)
        # Just before the next heartbeat, and between two policy reads.
        with at(242 + 59):
            self.assertEqual(monitoring_status(self.emp_a), "monitoring_active")

    def test_a_request_from_a_person_whose_membership_ended_does_not_mark_the_pc_seen(self):
        Membership.objects.filter(pk=self.device.membership_id).update(
            status=MembershipStatus.ENDED, end_reason=EndReason.REMOVED, ended_at=NOON
        )
        with at(10):
            self.assertEqual(self.api.get(CONFIG_URL).status_code, 401)
        self.assertIsNone(Device.objects.get(pk=self.device.pk).last_seen_at)

    def test_the_agent_call_limit_holds_a_waiting_agent_for_five_minutes(self):
        """Six heartbeats and one policy read a minute."""
        clock = {"now": 1_000_000.0}
        statuses = []
        with mock.patch.object(AgentCallThrottle, "timer", lambda throttle: clock["now"]):
            for second in range(0, 300, 10):
                clock["now"] = 1_000_000.0 + second
                # The credential was issued at NOON, so the server date is held there too.
                with at(second):
                    if second % 60 == 0:
                        statuses.append(self.api.get(CONFIG_URL).status_code)
                    body = heartbeat_body(monitoring_state="awaiting_start")
                    statuses.append(self.api.post(HEARTBEAT_URL, body, format="json").status_code)
        self.assertEqual(statuses, [200] * 35)
