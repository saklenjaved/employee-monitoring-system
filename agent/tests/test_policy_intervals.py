"""PC-1: the Admin's sample interval and idle threshold reach the samples. Each test tries to keep the local values."""
from datetime import datetime, timedelta, timezone

import pytest

from tests.fakes import FakeForeground, FakeIdle
from tests.test_launcher import Harness
from winagent.platform_base import ForegroundInfo


def policy(sample, idle):
    return {
        "policy_version": f"{sample}-{idle}",
        "monitoring": {"enabled": True, "days": [0, 1, 2, 3, 4, 5, 6], "start": "00:00", "end": "23:59"},
        "activity": {"sample_interval_seconds": sample, "idle_threshold_seconds": idle},
    }


class Run:
    """The real launcher and monitors. Only the server calls are replaced."""

    def __init__(self, tmp_path, sample, idle, idle_for=5.0):
        self.h = Harness(tmp_path, [], foreground=FakeForeground(ForegroundInfo("notepad.exe", None)))
        self.current = policy(sample, idle)
        self.h.api.get_config = lambda: self.current
        self.h.agent._flush = lambda mono: None
        self.h.agent._maybe_heartbeat = lambda *a: None
        self.h.agent._activity._reader = FakeIdle(idle_for)
        self.now = datetime(2026, 11, 2, 10, 0, tzinfo=timezone.utc)

    def run(self, seconds, step=1.0):
        end = self.h.clock_value + seconds
        while self.h.clock_value < end:
            self.h.agent.tick(self.now)
            self.h.clock_value += step
            self.now += timedelta(seconds=step)

    def events(self, kind):
        found = [e for e in self.h.queue.peek(1000) if e.event_type == kind]
        self.h.queue.ack({e.event_id for e in self.h.queue.peek(1000)})
        return found


@pytest.mark.parametrize("sample", [5, 30, 120])
@pytest.mark.parametrize("step", [1.0, 1.3])  # 1.3 s: ticks that run late, as on a busy PC
def test_application_time_agrees_with_the_clock(tmp_path, sample, step):
    run = Run(tmp_path, sample, 300)
    run.run(1200, step)
    durations = [e.payload["duration_seconds"] for e in run.events("app_focus")]
    assert set(durations) == {float(sample)}
    assert abs(sum(durations) - 1200) <= 1200 * 0.1


@pytest.mark.parametrize("threshold, state", [(60, "idle"), (100, "idle"), (101, "active"), (600, "active")])
def test_the_policy_idle_threshold_decides_the_state(tmp_path, threshold, state):
    run = Run(tmp_path, 30, threshold, idle_for=100.0)
    run.run(1)
    [sample] = run.events("activity_sample")
    assert sample.payload["state"] == state


def test_a_changed_policy_applies_without_a_restart(tmp_path):
    run = Run(tmp_path, 30, 600, idle_for=100.0)
    run.run(1)
    run.events("app_focus")
    run.current = policy(10, 60)
    run.h.clock_value += 10_000  # the next policy refresh is due
    run.run(1)
    queued = run.h.queue.peek(10)
    assert [e.payload.get("duration_seconds") for e in queued if e.event_type == "app_focus"] == [10.0]
    [activity] = [e for e in queued if e.event_type == "activity_sample"]
    assert (activity.payload["state"], activity.payload["sample_interval_seconds"]) == ("idle", 10.0)


def test_a_long_pause_gives_one_sample_not_a_burst(tmp_path):
    run = Run(tmp_path, 5, 300)
    run.run(1)
    run.events("app_focus")
    run.h.clock_value += 3600  # the PC slept
    run.run(4)
    assert len(run.events("app_focus")) == 1


@pytest.mark.parametrize("bad", [(4, 300), (30, 59), (301, 300), ("x", 300)])
def test_an_invalid_policy_keeps_the_last_good_values(tmp_path, bad):
    run = Run(tmp_path, 10, 60, idle_for=100.0)
    run.run(1)
    run.events("app_focus")
    run.current = policy(*bad)
    run.h.clock_value += 10_000
    run.run(1)
    queued = run.h.queue.peek(10)
    assert [e.payload["duration_seconds"] for e in queued if e.event_type == "app_focus"] == [10.0]
