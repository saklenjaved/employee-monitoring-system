"""What state one employee's PC is in, and what the Admin does next.

The Deployment page and the setup card on the person page both use this, so they never disagree.
"""
from django.utils import timezone

from .pairing import waiting_pcs_for
from .pairing import awaiting_first_contact
from .models import Device, MonitoringStart, SetupWindow
from .start import monitoring_statuses


# Connection stages a PC goes through, as (label, what the Admin should know).
STAGE_LABELS = {
    "waiting_install": ("Waiting for installation", "The employee has not installed WinAgent yet."),
    "pairing_pending": ("Waiting for employee approval", "WinAgent asked to connect. The employee approves the PC on their dashboard."),
    "connecting": ("Connecting", "Approved. WinAgent is connecting to the server."),
    "connected": ("Device connected", "The PC is online and checking in."),
    "offline": ("Device offline", "The PC has not checked in recently."),
    "failed": ("Connection failed", "WinAgent reported an error on this PC."),
}
# Monitoring states from devices.start, as (label, next step for the Admin).
MONITORING_LABELS = {
    "not_connected": ("Not started", ""),
    "ready_to_start": ("Not started", "Click Start monitoring. The employee then approves it on their dashboard."),
    "awaiting_consent": ("Waiting for employee approval", "Waiting for the employee to approve monitoring on their dashboard."),
    "start_requested": ("Start sent, PC offline", "The start is delivered when the PC is back online."),
    "starting": ("Start sent", "The agent picks it up at its next check-in, about a minute."),
    "monitoring_active": ("Monitoring active", "Monitoring is active."),
    "monitoring_paused": ("Monitoring paused", "Paused by the agent (outside monitoring hours or a remote session). It resumes by itself."),
    "device_offline": ("Device offline", "Waiting for the PC to come online."),
    "error": ("Error", "Monitoring could not start. Check the PC or contact IT."),
}


# Pill colors shared with the rest of the app: ok (green), wait (amber), bad (red), or muted (no color).
STAGE_TONE = {
    "waiting_install": "",
    "pairing_pending": "wait",
    "connecting": "wait",
    "connected": "ok",
    "offline": "",
    "failed": "bad",
}
MONITORING_TONE = {
    "not_connected": "",
    "ready_to_start": "",
    "awaiting_consent": "wait",
    "start_requested": "wait",
    "starting": "wait",
    "monitoring_active": "ok",
    "monitoring_paused": "wait",
    "device_offline": "",
    "error": "bad",
}


def deployment_row(person, device, statuses, link_open, teams, now, running=frozenset()):
    """One employee's deployment state, from the real device, pairing, setup window and monitoring records."""
    row = {
        "pk": person.pk,
        "name": person.full_name,
        "email": person.email,
        "teams": ", ".join(teams) or "No team",
        "device_name": "",
        "last_seen": None,
    }
    if device is None:
        waiting_approval = person.pk in link_open and waiting_pcs_for(person, now).exists()
        stage = "pairing_pending" if waiting_approval else "waiting_install"
        monitor_key = "not_connected"
    else:
        row["device_name"] = device.name
        row["last_seen"] = device.last_seen_at
        monitor_key = statuses[device.pk]
        if device.last_error_code:
            stage = "failed"
        elif device.is_online:
            stage = "connected"
        elif awaiting_first_contact(person, now) is not None:
            stage = "connecting"
        else:
            stage = "offline"
    row["stage"] = stage
    row["stage_label"], row["stage_help"] = STAGE_LABELS[stage]
    row["install"] = "waiting" if stage == "waiting_install" else "completed"
    row["install_label"] = "Not installed" if row["install"] == "waiting" else "Installed"
    row["monitor_key"] = monitor_key
    row["monitor_label"] = MONITORING_LABELS[monitor_key][0]
    if device is None:
        row["next_text"] = (
            "Setup link sent. Waiting for the employee to install WinAgent."
            if person.pk in link_open
            else "Send the setup link. The employee then downloads WinAgent from their dashboard."
        )
    elif stage == "connected":
        row["next_text"] = MONITORING_LABELS[monitor_key][1]
    elif stage == "pairing_pending":
        row["next_text"] = "Waiting for the employee to approve this PC on their dashboard."
    elif stage == "connecting":
        row["next_text"] = "Wait a minute. WinAgent is connecting to the server."
    elif stage == "offline":
        row["next_text"] = "Waiting for the PC to come online."
    else:
        row["next_text"] = "Ask the employee to reinstall WinAgent, or check the PC with IT."
    row["send_link"] = device is None and person.pk not in link_open
    row["resend_link"] = device is None and person.pk in link_open
    # A PC with no start running or asked for. An offline PC may be asked too: the start waits for it.
    # A PC that dropped offline while its authorization still runs is not offered another start.
    idle = monitor_key in ("ready_to_start", "error", "device_offline")
    row["can_start"] = device is not None and stage != "failed" and idle and device.pk not in running
    row["monitoring_active"] = monitor_key == "monitoring_active"
    row["stage_tone"] = STAGE_TONE[stage]
    row["monitor_tone"] = MONITORING_TONE[monitor_key]
    return row


def running_start_ids(devices, now):
    """Ids of the devices whose confirmed monitoring authorization has not run out."""
    return set(
        MonitoringStart.objects.filter(
            device__in=list(devices), status=MonitoringStart.Status.CONFIRMED, authorized_until__gt=now
        ).values_list("device_id", flat=True)
    )


def row_for(person, now=None):
    """The same row the Deployment page shows, for one employee."""
    now = now or timezone.now()
    device = (
        Device.objects.filter(organization=person.organization, user=person, is_active=True)
        .order_by("-last_seen_at", "-registered_at")
        .first()
    )
    statuses = monitoring_statuses([device] if device else [], now)
    link_open = set()
    if SetupWindow.objects.filter(
        organization=person.organization, user=person, closed_at__isnull=True, expires_at__gt=now
    ).exists():
        link_open.add(person.pk)
    return deployment_row(person, device, statuses, link_open, [], now, running_start_ids([device] if device else [], now))
