"""Time inside monitoring hours for which the server has no activity records (UX-365).

A PC that is asleep or shut down sends nothing, so this is worked out from the gaps between the
records. The server cannot tell why there is a gap: the PC may also have been without a network
(records then arrive later and the gap closes), or monitoring was not running.
"""
from datetime import datetime, time, timedelta, timezone as dt_timezone
from zoneinfo import ZoneInfo

from django.db.models import Min
from django.utils import timezone

from devices.models import Device
from monitoring.models import EventType, MonitoringPolicy
from monitoring.services import report_zone

from .services import _employee_events
from .summaries import _subtract, _union

# Shorter gaps are normal: a restart of WinAgent, or one missed sample.
SHORTEST_GAP = timedelta(minutes=5)
MAX_DAYS = 31  # the newest days of a longer range
MAX_PERIODS = 20  # the newest periods are listed; the total always counts them all

SECONDS_KEYS = {EventType.APP_FOCUS: "duration_seconds", EventType.ACTIVITY_SAMPLE: "sample_interval_seconds"}


def _instant(day, clock, zone):
    # In UTC, so that a length across a daylight saving change is the real time that passed.
    return datetime.combine(day, clock, tzinfo=zone).astimezone(dt_timezone.utc)


def _windows(policy, first_day, last_day):
    """The monitoring hours that can touch these report days, as merged (start, end) instants.

    Same rule as the agent and the server: each moment is judged by its own weekday. Hours that end
    before they start are therefore two parts of the same day, its early morning and its late evening.
    """
    zone = ZoneInfo(policy.timezone)
    start, end = policy.start_time, policy.end_time
    windows = []
    day = first_day - timedelta(days=1)  # the monitoring time zone can be a day away from the report one
    while day <= last_day + timedelta(days=1):
        if day.weekday() in policy.days:
            if start < end:
                windows.append((_instant(day, start, zone), _instant(day, end, zone)))
            elif start > end:
                midnight = _instant(day, time.min, zone)
                windows.append((midnight, _instant(day, end, zone)))
                windows.append((_instant(day, start, zone), _instant(day + timedelta(days=1), time.min, zone)))
        day += timedelta(days=1)
    return _union([(a, b) for a, b in windows if b > a])


def _events(employee, start, end):
    # A sample covers the time before it, so one captured just after `end` can still count.
    events = _employee_events(employee, start, end + timedelta(hours=1))
    return events.values_list("event_type", "captured_at", "payload")


def _covered(employee, start, end):
    """The times that an activity or application sample covers."""
    spans = []
    for kind, captured_at, payload in _events(employee, start, end):
        seconds = payload.get(SECONDS_KEYS[kind])
        if seconds:
            spans.append((captured_at - timedelta(seconds=seconds), captured_at))
    return _union(spans)


def no_data(employee, start_date, end_date, now=None):
    """Gaps for one employee between two report days. The caller has checked that the viewer may see them.

    Returns {"counted": False} when there is nothing to measure against, else the total seconds and
    the periods, newest first.
    """
    now = now or timezone.now()
    policy = MonitoringPolicy.objects.filter(organization=employee.organization).first()
    policy = policy or MonitoringPolicy(organization=employee.organization)  # a page view saves nothing
    devices = Device.objects.filter(organization=employee.organization, user=employee)
    since = devices.aggregate(first=Min("registered_at"))["first"]
    if since is None or not policy.enabled:
        return {"counted": False}

    # The newest records may still be on the PC, waiting for the next upload.
    until = now - timedelta(seconds=2 * policy.sync_interval_seconds + 2 * policy.sample_interval_seconds)
    if not (employee.is_active and devices.filter(is_active=True).exists()):
        # Nobody is monitored any more, so time after the last record is not a gap.
        past = _employee_events(employee).filter(captured_at__lte=now)
        latest = past.values_list("captured_at", flat=True).first()  # newest first
        until = min(until, latest) if latest else since

    zone = report_zone()
    # Only days that can have a gap: not before the first PC, not in the future. This also keeps the
    # date sums below inside the calendar, whatever dates the page address asks for.
    counted_from = since.astimezone(zone).date()
    started_later = start_date < counted_from
    start_date = max(start_date, counted_from)
    end_date = min(end_date, now.astimezone(zone).date())
    periods = []
    shortened = False
    checked = False  # was there any monitoring time to look at
    if start_date <= end_date:
        first_day = max(start_date, end_date - timedelta(days=MAX_DAYS - 1))
        shortened = first_day > start_date
        # The whole range at once, so that a gap over midnight is one gap.
        range_start = _instant(first_day, time.min, zone)
        range_end = _instant(end_date + timedelta(days=1), time.min, zone)
        low, high = max(range_start, since), min(range_end, until)
        wanted = [(max(a, low), min(b, high)) for a, b in _windows(policy, first_day, end_date)]
        wanted = [(a, b) for a, b in wanted if b > a]
        if wanted:
            checked = True
            for a, b in _subtract(wanted, _covered(employee, range_start, range_end)):
                if b - a >= SHORTEST_GAP:
                    periods.append(_period(a.astimezone(zone), b.astimezone(zone), (b - a).total_seconds()))
    periods.reverse()
    return {
        "counted": True,
        "checked": checked,
        "counted_from": counted_from if started_later else None,
        "seconds": sum(period["seconds"] for period in periods),
        "periods": periods[:MAX_PERIODS],
        "total_periods": len(periods),
        "shortened": shortened,
        "max_days": MAX_DAYS,
    }


def _period(start, end, seconds):
    """One row of the list. An end on a later day says which day."""
    end_text = end.strftime("%H:%M")
    if end.date() != start.date():
        end_text += f" ({end.day} {end:%b})"
    return {"day": start.date(), "start": start.strftime("%H:%M"), "end": end_text, "seconds": seconds}
