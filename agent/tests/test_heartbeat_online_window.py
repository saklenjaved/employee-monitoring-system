"""The server shows a PC as offline 90 s after its last heartbeat. These tests try to make a PC that is on
miss that window, or ask the server more often than its limit of 30 agent calls a minute allows."""

from pathlib import Path

import pytest

from tests.fake_http import FakeResponse
from tests.test_launcher import POLICY_JSON, START, TEN_AM, SIX_PM, Harness
from winagent.config import ConfigError, MonitoringConfig, load_config

SERVER_ONLINE_SECONDS = 90  # monitoring-platform: DEVICE_ONLINE_SECONDS
SERVER_CALLS_PER_MINUTE = 30  # monitoring-platform: the "agent_calls" throttle rate (config and heartbeat)


class Server:
    """Answers by address, so a test can run many ticks. Remembers when each call arrived."""

    def __init__(self, start=None):
        self.start = start
        self.harness = None
        self.calls = []  # (seconds, "config" | "heartbeat" | "events", status)
        self.lost_heartbeats = set()  # heartbeat numbers (0 first) that fail
        self.lost_status = 503
        self._heartbeats = 0

    def request(self, method, url, **kwargs):
        kind = "heartbeat" if "heartbeat" in url else "config" if "config" in url else "events"
        status, body = 200, {}
        if kind == "config":
            body = POLICY_JSON
        elif kind == "events":
            ids = [event["event_id"] for event in kwargs["json"]["events"]]
            body = {"accepted": ids, "duplicates": [], "rejected": []}
        else:
            if self._heartbeats in self.lost_heartbeats:
                status = self.lost_status
            body = {"start": self.start}
            self._heartbeats += 1
        self.calls.append((self.harness.clock_value, kind, status))
        return FakeResponse(status, body)

    def times(self, kind, only_ok=False):
        return [at for at, name, status in self.calls if name == kind and (status == 200 or not only_ok)]


def run(tmp_path, seconds, server, when=TEN_AM, authorized=True):
    """Tick the agent once a second, as run_forever does."""
    harness = Harness(tmp_path, [], authorized=authorized)
    server.harness = harness
    harness.http.request = server.request
    states = []
    for second in range(seconds):
        harness.clock_value = float(second)
        states.append(harness.agent.tick(when))
    return states


def gaps(times):
    return [later - earlier for earlier, later in zip(times, times[1:])]


def test_a_collecting_agent_sends_a_heartbeat_every_thirty_seconds(tmp_path):
    server = Server(start=START)
    run(tmp_path, 121, server)
    # The second one, at 1 s, confirms the start the first one brought.
    assert server.times("heartbeat") == [0, 1, 31, 61, 91]


def test_a_pc_paused_by_monitoring_hours_still_sends_a_heartbeat_every_thirty_seconds(tmp_path):
    server = Server(start=START)
    states = run(tmp_path, 121, server, when=SIX_PM)
    assert set(states) == {"paused_hours"}
    assert server.times("heartbeat") == [0, 1, 31, 61, 91]
    assert server.times("events") == []


@pytest.mark.parametrize("status", [429, 500, 503])
def test_one_lost_heartbeat_leaves_the_pc_inside_the_online_window(tmp_path, status):
    server = Server(start=START)
    server.lost_heartbeats, server.lost_status = {2}, status
    run(tmp_path, 181, server)
    longest = max(gaps(server.times("heartbeat", only_ok=True)))
    assert longest == 60
    assert longest < SERVER_ONLINE_SECONDS


def test_a_waiting_agent_stays_well_inside_the_server_call_limit(tmp_path):
    server = Server(start=None)
    states = run(tmp_path, 60, server, authorized=False)
    assert set(states) == {"awaiting_start"}
    assert server.times("heartbeat") == [0, 10, 20, 30, 40, 50]
    assert len(server.times("config")) + len(server.times("heartbeat")) <= SERVER_CALLS_PER_MINUTE


def test_a_rate_limited_waiting_agent_does_not_ask_faster(tmp_path):
    server = Server(start=None)
    server.lost_heartbeats, server.lost_status = set(range(100)), 429
    run(tmp_path, 60, server, authorized=False)
    assert server.times("heartbeat") == [0, 10, 20, 30, 40, 50]


def test_a_start_picked_up_while_waiting_is_confirmed_at_once_then_every_thirty_seconds(tmp_path):
    server = Server(start=START)
    run(tmp_path, 62, server, authorized=False)
    assert server.times("heartbeat") == [0, 1, 31, 61]


def test_the_default_heartbeat_is_thirty_seconds():
    assert MonitoringConfig().heartbeat_interval_seconds == 30


def test_a_config_written_by_the_installer_gets_the_thirty_second_heartbeat(tmp_path):
    path = tmp_path / "config.toml"
    path.write_text('[api]\nbase_url = "https://h.invalid/api/agent/v1"\ntimeout_seconds = 10\n', encoding="utf-8")
    assert load_config(path).monitoring.heartbeat_interval_seconds == 30


def test_the_example_config_uses_the_thirty_second_heartbeat():
    text = (Path(__file__).resolve().parents[1] / "config.example.toml").read_text(encoding="utf-8")
    assert "\nheartbeat_interval_seconds = 30\n" in text


@pytest.mark.parametrize("configured", [60, 300])
def test_a_local_config_cannot_make_one_lost_heartbeat_show_the_pc_offline(tmp_path, configured):
    """60 was in config.example.toml and 300 was the default. Two intervals must stay inside the window."""
    path = tmp_path / "config.toml"
    path.write_text(
        '[api]\nbase_url = "https://h.invalid/api/agent/v1"\n'
        f"[monitoring]\nheartbeat_interval_seconds = {configured}\n",
        encoding="utf-8",
    )
    try:
        effective = load_config(path).monitoring.heartbeat_interval_seconds
    except ConfigError:
        return  # refusing the value is a fine answer
    assert 2 * effective < SERVER_ONLINE_SECONDS, f"accepted {effective} s: one lost heartbeat shows the PC offline"
