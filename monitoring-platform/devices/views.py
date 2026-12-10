"""Admin pages for registration codes and device revocation."""
from collections import defaultdict
from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from accounts.permissions import role_required
from accounts.pin import set_pin
from accounts.ratelimit import client_ip, hit, too_many
from accounts.models import Role
from audit.services import record_event
from workforce.models import UserTeam
from workforce.services import get_person, people_for, visible_employees

from .forms import MonitoringPinForm, PairingApproveForm
from .pairing import (
    PairingError,
    approve_request,
    awaiting_first_contact,
    ensure_setup_window,
    issue_enrollment_token,
    issue_install_token,
    open_setup_window,
    open_window_for,
    waiting_pcs_for,
)
from .models import Device, PairingRequest, SetupWindow
from .start import give_consent, latest_pc_statuses, monitoring_statuses, ran_out_while_offline_ids, ready_to_start_ids, request_start, START_RAN_OUT_TEXT, timed_out_start_ids
from .services import (
    devices_with_errors,
    issue_registration_code,
    offline_devices,
    online_devices,
    revoke_device,
    send_setup_invitation,
)

# Guesses per network address per hour, on top of the per-employee lock in accounts.pin.
MONITORING_START_PER_IP_PER_HOUR = 30

PAIRING_MESSAGES = {
    "no_window": "The approval window is closed. Your Admin needs to start setup again.",
    "not_waiting": "That PC is no longer waiting. Check the list again.",
    "no_membership": "Your account is not active in this organization.",
}


@role_required(Role.ADMIN)
@require_POST
@never_cache
def registration_code_create(request, user_id):
    """Create a registration code for an Employee and show it once."""
    person = get_person(request.user, user_id)
    if person is None:
        raise Http404
    if person.role != Role.EMPLOYEE or not person.is_active:
        messages.error(request, "Registration codes can only be created for active Employees.")
        return redirect("person_detail", pk=person.pk)
    code, record = issue_registration_code(request.user, person)
    return render(request, "devices/registration_code.html", {"person": person, "code": code, "record": record})


@role_required(Role.ADMIN)
@require_POST
def monitoring_setup_start(request, user_id):
    """Admin: email the employee a sign-in link to set up monitoring. The email holds no code."""
    person = get_person(request.user, user_id)
    if person is None:
        raise Http404
    if person.role != Role.EMPLOYEE or not person.is_active:
        messages.error(request, "Monitoring setup can only be started for active Employees.")
        return redirect("person_detail", pk=person.pk)
    # The window lets this employee approve a waiting PC on their dashboard. Only one may be open per organization.
    _, error = open_setup_window(request.user, person)
    if error == "another_open":
        messages.error(request, "Another setup is still open in your organization. It closes after its time or when that employee approves a PC.")
        return redirect("person_detail", pk=person.pk)
    sent = send_setup_invitation(request, person)
    record_event(
        request.user,
        "monitoring_setup.started",
        organization=request.user.organization,
        target=person,
        detail="email sent" if sent else "email failed",
    )
    if sent:
        messages.success(request, f"{person.full_name} was emailed a sign-in link to set up monitoring.")
    else:
        messages.error(request, "The email could not be sent. Check the email settings with whoever runs the server.")
    return redirect("person_detail", pk=person.pk)


@role_required(Role.ADMIN)
@require_POST
def device_revoke(request, pk):
    device = Device.objects.filter(pk=pk, organization=request.user.organization).first()
    if device is None:
        raise Http404
    revoke_device(request.user, device)
    messages.success(request, f"Device '{device.name}' was revoked.")
    return redirect("person_detail", pk=device.user_id)


@role_required(Role.EMPLOYEE)
@require_POST
@never_cache
def monitoring_pin_set(request):
    """Employee: set or change their monitoring PIN. The current password is required."""
    form = MonitoringPinForm(request.POST, user=request.user)
    if form.is_valid():
        set_pin(request.user, form.cleaned_data["pin"])
        messages.success(request, "Your monitoring PIN is saved.")
    else:
        for errors in form.errors.values():
            for error in errors:
                messages.error(request, error)
    return redirect("dashboard_me")


@role_required(Role.EMPLOYEE)
@require_POST
@never_cache
def monitoring_start(request):
    """Employee: ask the agent on their already-approved PC to start monitoring. No PIN is needed."""
    ip_key = f"monitoring-start-ip:{client_ip(request)}"
    if too_many(ip_key, MONITORING_START_PER_IP_PER_HOUR):
        messages.error(request, "Too many attempts from this network. Try again later.")
        return redirect("dashboard_me")
    hit(ip_key, 60 * 60)

    _, reason = give_consent(request.user)
    if reason == "no_pc":
        messages.error(request, "No computer is connected to your account yet.")
    elif reason == "not_approved":
        messages.error(request, "Your administrator has not approved monitoring yet.")
    elif reason == "not_registered":
        messages.error(request, "Your PC has not connected yet. Start WinAgent on your PC, then try again.")
    else:
        messages.success(request, "Monitoring is starting on your PC. It shows Monitoring Active once the agent confirms.")
    return redirect("dashboard_me")


DEPLOY_SCRIPT = """# Silent install of WinAgent for one signed-in user. No admin rights needed. Run it as the signed-in user.
# Intune: run as "User". RMM or logon script: run in the user's session.
param(
    [Parameter(Mandatory = $true)][string]$OrgToken,
    [string]$Installer = "$PSScriptRoot\\{installer}",
    [string]$CaFile = "",
    [switch]$Screenshots   # also turn on screenshots on this PC. The organization's screenshot policy must be on too.
)
$installArgs = @('/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/SP-', '/APIURL={api_url}', "/ORGTOKEN=$OrgToken")
if ($CaFile) {{ $installArgs += "/CAFILE=$CaFile" }}
if ($Screenshots) {{ $installArgs += '/SCREENSHOTS=1' }}
$process = Start-Process -FilePath $Installer -ArgumentList $installArgs -PassThru
$process | Wait-Process -Timeout 180 -ErrorAction SilentlyContinue
if ($process.HasExited) {{ exit $process.ExitCode }} else {{ exit 1 }}
"""


def _agent_api_url(request):
    """The https address the agent connects to, or None. AGENT_BASE_URL wins, so the dashboard itself may be on http in development."""
    configured = settings.AGENT_BASE_URL
    if configured:
        return configured if configured.startswith("https://") else None
    return request.build_absolute_uri("/api/agent/v1") if request.is_secure() else None


CONNECTION_FILTERS = (
    ("", "All connection states"),
    ("pairing_pending", "Waiting for employee approval"),
    ("connecting", "Connecting"),
    ("online", "PC online"),
    ("connected", "Device connected"),
    ("offline", "Device offline"),
    ("failed", "Connection failed"),
    ("ready_to_start", "Ready to start"),  # for monitoring; short so the select does not cut it off
    ("start_timed_out", "Start timed out"),
)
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
    "ready_to_start": ("Not started", "Open the person's page and click Start monitoring."),
    "awaiting_consent": ("Waiting for employee approval", "Waiting for the employee to approve monitoring on their dashboard."),
    "start_requested": ("Start sent, PC offline", "The start is delivered when the PC is back online."),
    "starting": ("Start sent", "The agent picks it up at its next check-in, about a minute."),
    "monitoring_active": ("Monitoring active", "Monitoring is active."),
    "monitoring_paused": ("Monitoring paused", "Paused by the agent (outside monitoring hours or a remote session). It resumes by itself."),
    "device_offline": ("Device offline", "Waiting for the PC to come online."),
    "start_timed_out": ("Start timed out", "The start was not confirmed in time. Start monitoring again from the person's page."),
    "error": ("Error", "WinAgent reported an error on this PC."),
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
    "start_timed_out": "bad",
    "error": "bad",
}


def _deployment_row(person, device, statuses, link_open, teams, now, ran_out=()):
    """One employee's deployment state, from the real device, pairing, setup window and monitoring records."""
    row = {
        "pk": person.pk,
        "name": person.full_name,
        "email": person.email,
        "teams": ", ".join(teams) or "No team",
        "has_pc": device is not None,
        "device_name": "",
        "last_seen": None,
        "url": reverse("dashboard_employee", args=[person.pk]),
        "person_url": reverse("person_detail", args=[person.pk]),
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
        elif getattr(awaiting_first_contact(person, now), "device_id", None) == device.pk:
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
        row["next_text"] = START_RAN_OUT_TEXT if device.pk in ran_out else "Waiting for the PC to come online."
    else:
        row["next_text"] = "Reinstall WinAgent on this PC, or check the PC with IT."
    row["send_link"] = device is None and person.pk not in link_open
    row["can_start"] = stage == "connected" and monitor_key == "ready_to_start"
    row["monitoring_active"] = monitor_key == "monitoring_active"
    row["stage_tone"] = STAGE_TONE[stage]
    row["monitor_tone"] = MONITORING_TONE[monitor_key]
    return row


def _deployment_summary(rows):
    """Card numbers, all from the rows (not from the filtered list)."""
    return {
        "employees": len(rows),
        "installed": sum(r["has_pc"] for r in rows),  # a PC waiting for approval belongs to nobody yet
        "connected": sum(r["stage"] == "connected" for r in rows),
        "pending_setup": sum(
            r["install"] == "completed" and r["monitor_key"] not in ("monitoring_active", "monitoring_paused") for r in rows
        ),
        "monitoring_active": sum(r["monitoring_active"] for r in rows),
        "failed": sum(r["stage"] == "failed" for r in rows),
        "needs_link": sum(r["send_link"] for r in rows),
        "waiting_approval": sum(r["stage"] == "pairing_pending" for r in rows),
        "ready": sum(r["can_start"] for r in rows),
        "offline": sum(r["stage"] == "offline" for r in rows),
    }


def _deployment_rows(admin, query="", connection="", now=None):
    """Rows for the table (after search and filters), the summary cards and the four steps."""
    now = now or timezone.now()
    employees = list(visible_employees(admin).filter(is_active=True).order_by("full_name"))
    latest, statuses = latest_pc_statuses(admin.organization, employees, now)
    link_open = set(
        SetupWindow.objects.filter(
            organization=admin.organization, user__in=employees, closed_at__isnull=True, expires_at__gt=now
        ).values_list("user_id", flat=True)
    )
    team_names = defaultdict(list)
    for user_id, team_name in UserTeam.objects.filter(organization=admin.organization, user__in=employees).values_list(
        "user_id", "team__name"
    ):
        team_names[user_id].append(team_name)
    ran_out = ran_out_while_offline_ids(list(latest.values()), statuses, now)
    person_rows = [
        _deployment_row(person, latest.get(person.pk), statuses, link_open, sorted(team_names[person.pk]), now, ran_out)
        for person in employees
    ]
    summary = _deployment_summary(person_rows)
    # Counted over every PC, not the one per person above, so a second PC cannot hide a timeout from the hint.
    all_pcs = list(Device.objects.filter(organization=admin.organization, user__in=employees, is_active=True))
    summary["timed_out"] = len(timed_out_start_ids(all_pcs, statuses))
    # The table lists PCs. A person with no PC yet is on the People list, with their setup state.
    # "failed", "offline" and "online" are what the dashboard counts, so they list every such PC.
    if connection == "failed":
        rows = _every_owner_rows(admin, devices_with_errors(admin.organization), now)
    elif connection == "offline":
        rows = _every_owner_rows(admin, offline_devices(admin.organization), now)
    elif connection == "online":
        rows = _every_owner_rows(admin, online_devices(admin.organization), now)
    else:
        rows = _pc_rows(admin, employees, now) + _waiting_pc_rows(admin, now)
    needle = query.strip().lower()
    shown = [
        r for r in rows
        if (not needle or needle in r["name"].lower() or needle in r["email"].lower())
        and _matches_connection(r, connection)
    ]
    return shown, summary


def _waiting_pc_rows(admin, now):
    """PCs that asked to connect and wait for an employee to approve them. Same count as the dashboard."""
    requests = PairingRequest.objects.filter(
        organization=admin.organization, status=PairingRequest.Status.PENDING, expires_at__gt=now
    ).order_by("requested_at", "pk")
    rows = []
    for request in requests:
        rows.append({
            "pk": None,
            "name": "Not approved yet",
            "email": "",
            "device_name": request.device_name or "PC without a name",
            "last_seen": None,
            "url": "",
            "person_url": "",
            "install": "completed",
            "install_label": "Installed",
            "stage": "pairing_pending",
            "stage_label": STAGE_LABELS["pairing_pending"][0],
            "stage_help": STAGE_LABELS["pairing_pending"][1],
            "stage_tone": STAGE_TONE["pairing_pending"],
            "monitor_label": MONITORING_LABELS["not_connected"][0],
            "monitor_tone": "",
            "next_text": "Waiting for an employee to approve this PC.",
        })
    return rows


def _pc_rows(admin, employees, now):
    """One row per active PC of the given Employees, so a person with two PCs has two rows."""
    devices = list(
        Device.objects.filter(organization=admin.organization, user__in=employees, is_active=True)
        .select_related("user")
        .order_by("user__full_name", "name", "pk")
    )
    statuses = monitoring_statuses(devices, now)
    team_names = defaultdict(list)
    for user_id, team_name in UserTeam.objects.filter(
        organization=admin.organization, user__in=employees
    ).values_list("user_id", "team__name"):
        team_names[user_id].append(team_name)
    ready = ready_to_start_ids(devices, statuses)
    timed_out = timed_out_start_ids(devices, statuses)  # the same rule as the dashboard count
    ran_out = ran_out_while_offline_ids(devices, statuses, now)
    rows = []
    for device in devices:
        row = _deployment_row(device.user, device, statuses, set(), sorted(team_names[device.user_id]), now, ran_out)
        row["online"] = device.is_online  # also a PC with an agent error: it is still checking in
        row["start_timed_out"] = device.pk in timed_out
        # The person page starts monitoring for the person, not for one PC. While it is on or starting, there is no button.
        not_ready = statuses[device.pk] == "ready_to_start" and device.pk not in ready
        old_timeout = statuses[device.pk] == "start_timed_out" and device.pk not in timed_out
        if not_ready or old_timeout:
            row["can_start"] = False
            row["next_text"] = "Monitoring is on or starting on this person's other PC."
        rows.append(row)
    return rows


def _every_owner_rows(admin, found, now):
    """One row for every PC in `found`, also PCs of people who are not active Employees (Managers, Admins,
    deactivated people). The other lists show only active Employees' PCs."""
    devices = list(found.select_related("user").order_by("user__full_name", "name", "pk"))
    statuses = monitoring_statuses(devices, now)
    team_names = defaultdict(list)
    for user_id, team_name in UserTeam.objects.filter(
        organization=admin.organization, user__in=[device.user_id for device in devices]
    ).values_list("user_id", "team__name"):
        team_names[user_id].append(team_name)
    # One query for the people this Admin may open, instead of one lookup per row.
    openable = set(people_for(admin).values_list("pk", flat=True))
    ran_out = ran_out_while_offline_ids(devices, statuses, now)
    rows = []
    for device in devices:
        person = device.user
        row = _deployment_row(person, device, statuses, set(), sorted(team_names[person.pk]), now, ran_out)
        if person.role != Role.EMPLOYEE or not person.is_active:
            # Only an Employee has a monitoring page. Other people open on their People page, if they have one.
            row["url"] = row["person_url"] if person.pk in openable else ""
        if person.pk not in openable:
            row["person_url"] = ""
        rows.append(row)
    return rows


def _matches_connection(row, connection):
    """The connection filter matches a PC's stage, the PCs online, ready for Start monitoring, or timed-out starts.

    "Not connected now" is on the People list.
    """
    if not connection or connection in ("offline", "online"):  # these rows are already chosen; some show an error stage
        return True
    if connection == "ready_to_start":
        return row.get("can_start", False)
    if connection == "start_timed_out":
        return row.get("start_timed_out", False)
    return row["stage"] == connection


def _setup_steps(summary):
    """The four setup steps, each done only when every active employee has reached it. Live from the records."""
    total = summary["employees"]
    done = [
        (f"Employee account is active ({total})", total > 0),
        (f"WinAgent installed ({summary['installed']} of {total})", total > 0 and summary["installed"] == total),
        (f"PC connected and approved ({summary['connected']} of {total})", total > 0 and summary["connected"] == total),
        (f"Monitoring active ({summary['monitoring_active']} of {total})", total > 0 and summary["monitoring_active"] == total),
    ]
    current = next((i for i, (_, finished) in enumerate(done) if not finished), None)
    return [
        {"label": label, "done": finished, "current": index == current}
        for index, (label, finished) in enumerate(done)
    ]


def _deployment_context(request, token=None):
    installer = Path(settings.AGENT_INSTALLER_PATH)
    query = request.GET.get("q", "")
    connection = request.GET.get("connection", "")
    rows, summary = _deployment_rows(request.user, query, connection)
    return {
        "api_url": _agent_api_url(request) or request.build_absolute_uri("/api/agent/v1"),
        "installer_name": installer.name,
        "installer_ready": installer.is_file(),
        "token": token,
        "has_token": bool(request.user.organization.enrollment_token_hash),
        "rows": rows,
        "summary": summary,
        "setup_steps": _setup_steps(summary),
        "query": query,
        "connection": connection,
        "connection_filters": CONNECTION_FILTERS,
        "filtered": bool(query or connection),
    }


@role_required(Role.ADMIN)
@never_cache
def deployment(request):
    """Admin: how to push the agent to every PC with an IT tool. The token is shown only when just made."""
    return render(request, "devices/deployment.html", _deployment_context(request))


@role_required(Role.ADMIN)
@require_POST
@never_cache
def deployment_token_new(request):
    """Admin: make a new organization installer token. It replaces the old one and is shown once."""
    token = issue_enrollment_token(request.user.organization)
    record_event(request.user, "enrollment_token.issued", organization=request.user.organization, target=request.user.organization)
    return render(request, "devices/deployment.html", _deployment_context(request, token=token))


@role_required(Role.ADMIN)
def deployment_installer(request):
    """Admin: download the built installer, for IT to push. It holds no secret."""
    installer = Path(settings.AGENT_INSTALLER_PATH)
    if not installer.is_file():
        raise Http404
    return FileResponse(installer.open("rb"), as_attachment=True, filename=installer.name)


@role_required(Role.ADMIN)
def deployment_script(request):
    """Admin: download the PowerShell script IT runs on each PC. It holds no secret; the token is a parameter."""
    api_url = _agent_api_url(request) or request.build_absolute_uri("/api/agent/v1")
    script = DEPLOY_SCRIPT.format(installer=Path(settings.AGENT_INSTALLER_PATH).name, api_url=api_url)
    response = HttpResponse(script, content_type="text/plain; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="Deploy-WinAgent.ps1"'
    return response


@role_required(Role.EMPLOYEE)
@require_POST
@never_cache
def install_package(request):
    """Employee: download the WinAgent installer for this employee's own PC. The employee must tick the consent box.

    Each download opens a short approval window (for the one password step) and gets a new token.
    The token is never logged or audited.
    """
    # Every check comes before the window is opened: an open window blocks the other employees,
    # so a request that gives no file must not open one.
    # The employee must approve the installation first. Nothing is issued without it.
    if request.POST.get("consent") != "yes":
        messages.error(request, "Tick the box to approve installing WinAgent on this PC.")
        return redirect("dashboard_me")
    installer = Path(settings.AGENT_INSTALLER_PATH)
    if not installer.is_file():
        messages.error(request, "The installer is not available on this server. Ask your Admin.")
        return redirect("dashboard_me")
    # The agent always connects over https. The dashboard may be on http only in development.
    if not request.is_secure() and not settings.DEV_MODE:
        messages.error(request, "Open this site over https and try again. The setup file holds a one-time token.")
        return redirect("dashboard_me")
    api_url = _agent_api_url(request)
    if api_url is None:
        messages.error(request, "The server's https address for agents is not set. Ask your Admin (AGENT_BASE_URL).")
        return redirect("dashboard_me")
    window = ensure_setup_window(request.user)
    if window is None:
        messages.error(request, "Another employee is connecting a PC right now. Try again in a few minutes.")
        return redirect("dashboard_me")
    token = issue_install_token(window)
    record_event(request.user, "setup.install_package_downloaded", organization=request.user.organization, target=window)
    # One file, no zip or script. The token is in the file name, and the installer reads it from there.
    return FileResponse(installer.open("rb"), as_attachment=True, filename=f"WinAgentSetup-{token}.exe")


@role_required(Role.ADMIN)
@require_POST
def admin_monitoring_start(request, user_id):
    """Admin: start monitoring on an employee's PC that the employee already approved. The employee is not asked.

    The agent on that PC is running and checks in about once a minute, so it picks the start up then.
    """
    person = get_person(request.user, user_id)
    if person is None:
        raise Http404
    if person.role != Role.EMPLOYEE or not person.is_active:
        messages.error(request, "Monitoring can only be started for active Employees.")
        return redirect("person_detail", pk=person.pk)
    _, reason = request_start(person, actor=request.user)
    if reason == "no_pc":
        messages.error(request, f"{person.full_name} has no connected PC yet. Start monitoring setup first.")
    else:
        messages.success(request, f"Monitoring is starting for {person.full_name}. Their PC must check in within 10 minutes, or you need to start it again.")
    return redirect("person_detail", pk=person.pk)


@role_required(Role.EMPLOYEE)
@require_POST
@never_cache
def pairing_approve(request, request_id):
    """Employee: approve one waiting PC after re-entering the account password."""
    form = PairingApproveForm(request.POST, user=request.user)
    if not form.is_valid():
        messages.error(request, form.errors["current_password"][0])
        return redirect("dashboard_me")
    try:
        device = approve_request(request.user, request_id)
    except PairingError as error:
        messages.error(request, PAIRING_MESSAGES[error.code])
    else:
        messages.success(request, f"{device.name} is connected. Monitoring begins when your Administrator starts it.")
    return redirect("dashboard_me")
