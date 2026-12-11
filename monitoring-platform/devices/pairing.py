"""Connecting a new PC without a code (docs/architecture-and-features.md, section 5.3).

Flow: an Admin opens a setup window for an employee. The PC asks to connect and gets a pairing request
with no account attached. While the window is open, the employee sees the waiting PC on their dashboard
and approves it with their password. Approval creates the device for that employee and queues the
monitoring. The agent then collects its credential once, using a secret token it kept.
"""
import hashlib
import hmac
import re
import secrets
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import F, Q
from django.urls import reverse
from django.utils import timezone

from accounts.models import Role
from accounts.services import active_membership
from audit.services import record_event
from notifications.services import notify, notify_admins
from organizations.models import Organization

from .models import Device, MonitoringStart, PairingRequest, SetupWindow
from .services import hash_secret


class PairingError(Exception):
    """A pairing step that cannot be done. `code` is a short reason for the message shown to the user."""

    def __init__(self, code):
        super().__init__(code)
        self.code = code


def _close_expired_windows(organization, now):
    SetupWindow.objects.filter(organization=organization, closed_at__isnull=True, expires_at__lte=now).update(
        closed_at=now
    )


def _own_window(user, opened_by, now):
    """The employee's open window, or a new one. Each employee has at most one open window."""
    window = SetupWindow.objects.select_for_update().filter(
        organization=user.organization, user=user, closed_at__isnull=True
    ).first()
    if window is not None:
        return window, False
    # The employee's install token carries over, so an installed PC keeps its token across setup windows.
    # Only a new download replaces it.
    previous = SetupWindow.objects.filter(organization=user.organization, user=user).order_by("-opened_at").first()
    try:
        with transaction.atomic():
            window = SetupWindow.objects.create(
                organization=user.organization,
                user=user,
                install_token_hash=previous.install_token_hash if previous else "",
                opened_by=opened_by,
                opened_at=now,
                expires_at=now + timedelta(minutes=settings.SETUP_WINDOW_MINUTES),
            )
    except IntegrityError:
        # A double click: the other request made the window first.
        return SetupWindow.objects.get(user=user, closed_at__isnull=True), False
    return window, True


def open_setup_window(actor, employee, now=None):
    """An Admin opens a setup window for `employee`, or gives their open one a fresh full time."""
    now = now or timezone.now()
    with transaction.atomic():
        _close_expired_windows(employee.organization, now)
        window, created = _own_window(employee, actor, now)
        if not created:
            window.opened_by = actor
            window.expires_at = now + timedelta(minutes=settings.SETUP_WINDOW_MINUTES)
            window.save(update_fields=["opened_by", "expires_at"])
        record_event(actor, "setup_window.opened", organization=employee.organization, target=window)
    return window


def ensure_setup_window(user, now=None):
    """The approval window for this employee's own download. Other employees' windows do not block it."""
    now = now or timezone.now()
    with transaction.atomic():
        _close_expired_windows(user.organization, now)
        window, _ = _own_window(user, user, now)
    return window


def open_window_for(user, now=None):
    now = now or timezone.now()
    return SetupWindow.objects.filter(
        organization=user.organization, user=user, closed_at__isnull=True, expires_at__gt=now
    ).first()


def issue_enrollment_token(organization):
    """A new enrollment token for the organization's installer. Shown once; only its hash is kept."""
    token = secrets.token_urlsafe(24)
    organization.enrollment_token_hash = hash_secret(token)
    organization.save(update_fields=["enrollment_token_hash"])
    return token


def owner_for_token(token):
    """Who this enrollment token belongs to: (organization, employee).

    Two kinds of token work. An organization's installer token names no employee: (organization, None).
    The token in an employee's install package names that employee. It keeps working after its setup window
    closes, so an installed PC can ask to connect again. It stops only when the employee downloads a new
    installer. Approval still needs an open window and the employee's password. An unknown token gives
    (None, None).
    """
    if not token:
        return None, None
    token_hash = hash_secret(token)
    organization = Organization.objects.filter(enrollment_token_hash=token_hash, is_active=True).first()
    if organization is not None:
        return organization, None
    window = SetupWindow.objects.filter(
        install_token_hash=token_hash, organization__is_active=True, user__is_active=True
    ).select_related("organization", "user").order_by("-opened_at").first()
    if window is None:
        return None, None
    # Only the employee's current token counts. An older download's token stops with the next download.
    current = SetupWindow.objects.filter(user=window.user).order_by("-opened_at").first()
    if current is None or current.install_token_hash != token_hash:
        return None, None
    return window.organization, window.user


def organization_for_token(token):
    """The active organization that owns this enrollment token, or None."""
    return owner_for_token(token)[0]


def issue_install_token(window):
    """A new install token for this setup window. It replaces the previous one, so only the latest download works."""
    token = secrets.token_urlsafe(24)
    window.install_token_hash = hash_secret(token)
    window.save(update_fields=["install_token_hash"])
    return token


def create_pairing_request(details, organization, intended_user=None, now=None):
    """A PC asks to connect. Returns (request, poll_token). The token is shown once, to the agent.

    A PC that asks again while its earlier request is still waiting gets that same request back, with a new
    poll token. So each PC has at most one card on the dashboard, however often the agent retries.
    """
    now = now or timezone.now()
    token = secrets.token_urlsafe(32)
    with transaction.atomic():
        request = (
            PairingRequest.objects.select_for_update()
            .filter(
                organization=organization,
                intended_user=intended_user,
                device_name=details["device_name"],
                status=PairingRequest.Status.PENDING,
                expires_at__gt=now,
            )
            .order_by("-requested_at")
            .first()
        )
        if request is None:
            request = PairingRequest(
                organization=organization, intended_user=intended_user, device_name=details["device_name"]
            )
        # The newest request wins. The old poll token stops working, and the agent that asked gets the new one.
        request.poll_token_hash = hash_secret(token)
        request.os_version = details["os_version"]
        request.agent_version = details["agent_version"]
        request.architecture = details.get("architecture", "")
        request.requested_at = now
        request.expires_at = now + timedelta(minutes=settings.PAIRING_REQUEST_MINUTES)
        request.save()
        _tell_employee_pc_is_ready(request, now)
    return request, token


def _tell_employee_pc_is_ready(request, now):
    """Notify the employee who can approve this PC right now. Nobody is told when no employee can see it."""
    employee = request.intended_user
    if employee is None:
        # An organization-token PC: the one employee with an Admin-opened window, if there is only one.
        window = SetupWindow.objects.filter(
            organization=request.organization,
            closed_at__isnull=True,
            expires_at__gt=now,
            opened_by__role=Role.ADMIN,
        ).first()
        employee = window.user if window else None
    if employee is None or not waiting_pcs_for(employee, now).filter(pk=request.pk).exists():
        return
    # The name comes from the PC and goes into an email, so spaces and symbols that could form a message are dropped.
    name = re.sub(r"[^A-Za-z0-9._-]", "", request.device_name)[:63]
    if request.intended_user_id is None:
        # An organization-token PC names nobody, so it is never called "your PC".
        message = f"A PC named {name} is waiting to connect. Approve it on your dashboard only if it is your computer."
    else:
        message = f"Your PC {name} is ready. Approve it on your dashboard."
    notify(
        employee,
        message,
        reverse("dashboard_me"),
        dedupe_key=f"pc:{request.pk}",
    )


def waiting_pcs_for(user, now=None):
    """PCs the employee may approve right now: open window, and requests still waiting since it opened.

    A PC from the employee's own installer is shown only to that employee. A PC installed with the
    organization's token names nobody, so it is shown only when this employee's window was opened by an
    Admin and no other Admin-opened window exists. Otherwise one person could approve another's PC.
    """
    now = now or timezone.now()
    window = open_window_for(user, now)
    if window is None:
        return PairingRequest.objects.none()
    shown = Q(intended_user=user)
    admin_windows = list(
        SetupWindow.objects.filter(
            organization=window.organization,
            closed_at__isnull=True,
            expires_at__gt=now,
            opened_by__role=Role.ADMIN,
        ).values_list("pk", flat=True)[:2]
    )
    if admin_windows == [window.pk]:
        shown |= Q(intended_user__isnull=True)
    # A PC that asked a few minutes before the window opened is still shown, since its request is not yet expired.
    earliest = window.opened_at - timedelta(minutes=settings.PAIRING_REQUEST_MINUTES)
    return PairingRequest.objects.filter(
        shown,
        organization=window.organization,
        status=PairingRequest.Status.PENDING,
        expires_at__gt=now,
        requested_at__gte=earliest,
    )


def awaiting_first_contact(user, now=None):
    """The PC this employee approved a moment ago, whose agent has not checked in since. None if there is none.

    The agent collects its credential within seconds of the approval. Until it does, the dashboard says
    "Connecting" instead of "PC offline". After PAIRING_REQUEST_MINUTES it counts as offline again.
    """
    now = now or timezone.now()
    return (
        PairingRequest.objects.filter(
            device__user=user,
            device__is_active=True,
            status=PairingRequest.Status.APPROVED,
            approved_at__gte=now - timedelta(minutes=settings.PAIRING_REQUEST_MINUTES),
        )
        .filter(Q(device__last_seen_at__isnull=True) | Q(device__last_seen_at__lt=F("approved_at")))
        .select_related("device")
        .order_by("-approved_at")
        .first()
    )


def approve_request(user, request_id, now=None):
    """The employee approves one waiting PC. Creates or updates the device. It does not start monitoring."""
    now = now or timezone.now()
    with transaction.atomic():
        window = SetupWindow.objects.select_for_update().filter(
            user=user, closed_at__isnull=True, expires_at__gt=now
        ).first()
        if window is None:
            raise PairingError("no_window")
        request = PairingRequest.objects.select_for_update().filter(pk=request_id).first()
        if request is None or request not in waiting_pcs_for(user, now):
            raise PairingError("not_waiting")
        membership = active_membership(user, user.organization)
        if membership is None:
            raise PairingError("no_membership")
        # The same PC approved again reuses its device, so no duplicate Device rows appear.
        device = (
            Device.objects.select_for_update()
            .filter(organization=user.organization, user=user, name=request.device_name)
            .order_by("-registered_at")
            .first()
        )
        if device is None:
            device = Device(organization=user.organization, user=user, membership=membership, name=request.device_name)
        # Approving again also brings back a PC that was revoked, since the employee chose to approve it.
        device.is_active = True
        device.membership = membership
        device.os_version = request.os_version
        device.agent_version = request.agent_version
        device.architecture = request.architecture
        # The real credential is issued when the agent collects it. Until then, nothing valid exists.
        device.credential_hash = hash_secret(secrets.token_urlsafe(32))
        device.credential_expires_at = now
        device.save()
        request.status = PairingRequest.Status.APPROVED
        request.approved_by = user
        request.approved_at = now
        request.device = device
        request.save(update_fields=["status", "approved_by", "approved_at", "device"])
        window.closed_at = now
        window.save(update_fields=["closed_at"])
        record_event(user, "device.pairing_approved", organization=user.organization, target=device)
        notify_admins(
            user.organization,
            f"{user.full_name}'s PC {device.name} is connected. You can start monitoring.",
            reverse("person_detail", args=[user.pk]),
            dedupe_key=f"connected:{request.pk}",
        )
        # Approving the PC only registers it. Monitoring starts later: the Admin asks, then the employee confirms.
        # A start left pending from an earlier approval of this PC is replaced, so only one stays pending.
        MonitoringStart.objects.filter(device=device, status=MonitoringStart.Status.PENDING).update(
            status=MonitoringStart.Status.EXPIRED
        )
    return device


def renew_credential(device, now=None):
    """Issue a fresh credential for an already-approved device. Returns (credential, expires_at).

    No employee approval is needed: the agent proves itself with its current credential. The old
    credential stops working as soon as this runs.
    """
    now = now or timezone.now()
    credential = secrets.token_urlsafe(32)
    device.credential_hash = hash_secret(credential)
    device.credential_expires_at = now + timedelta(days=settings.AGENT_CREDENTIAL_DAYS)
    device.save(update_fields=["credential_hash", "credential_expires_at"])
    return credential, device.credential_expires_at


def _token_matches(request, token):
    return hmac.compare_digest(hash_secret(token), request.poll_token_hash)


def poll_pairing(request_id, token, now=None):
    """The agent asks how its request is going. Returns a status dict, or None if the request or token is wrong.

    The credential is issued on the first poll after approval and never again.
    """
    now = now or timezone.now()
    with transaction.atomic():
        request = PairingRequest.objects.select_for_update().filter(pk=request_id).first()
        if request is None or not _token_matches(request, token):
            return None
        if request.status == PairingRequest.Status.PENDING and request.expires_at <= now:
            request.status = PairingRequest.Status.EXPIRED
            request.save(update_fields=["status"])
        if request.status == PairingRequest.Status.PENDING:
            return {"status": "pending"}
        if request.status == PairingRequest.Status.EXPIRED:
            return {"status": "expired"}
        if request.credential_delivered_at is not None:
            return {"status": "delivered"}  # the credential was already handed over; it is never repeated
        device = request.device
        if not device.is_active:
            return {"status": "expired"}
        credential = secrets.token_urlsafe(32)
        device.credential_hash = hash_secret(credential)
        device.credential_expires_at = now + timedelta(days=settings.AGENT_CREDENTIAL_DAYS)
        device.save(update_fields=["credential_hash", "credential_expires_at"])
        request.credential_delivered_at = now
        request.save(update_fields=["credential_delivered_at"])
        return {
            "status": "approved",
            "device_id": str(device.id),
            "credential": credential,
            "expires_at": device.credential_expires_at,
        }
