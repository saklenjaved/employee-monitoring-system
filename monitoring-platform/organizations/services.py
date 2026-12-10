from datetime import timedelta
from zoneinfo import ZoneInfo

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Count, Q
from django.utils import timezone

from accounts.activation import MAX_WRONG_TRIES, latest_code
from accounts.models import ActivationCode, MembershipStatus, Role, User
from accounts.services import (
    open_invitation,
    pending_membership,
    platform_admins,
    send_activation_code,
    set_user_active,
)
from audit.services import record_event
from devices.models import Device

from .models import Organization
from .notices import send_account_notice, send_organization_notice


def _display_time(moment):
    """One date format across the Super Admin pages: "6 Dec 2026, 07:06 PM" (same as the audit log)."""
    local = moment.astimezone(ZoneInfo(settings.DISPLAY_TIMEZONE))
    return f"{local.day} {local:%b %Y}, {local:%I:%M %p}"


INVITATION_STALE_DAYS = 3  # an Admin invitation open longer than this is worth a nudge


def attention_reasons(active_admins, stale_invite_days, employee_count, device_count, online_count):
    """The reasons an active organization needs the Super Admin, worst first. An empty list means all clear.

    One rule for the platform dashboard and the organization page, so they never disagree.
    """
    reasons = []
    if not active_admins:
        reasons.append("No active Admin")
    if stale_invite_days:
        reasons.append(f"Invitation not accepted for {stale_invite_days} days")
    if employee_count and not device_count:
        reasons.append("No PC connected")
    elif device_count and not online_count:
        reasons.append(f"No PC online (0 of {device_count})")
    return reasons


def add_invitation_notes(admins):
    """Give each pending Admin an `invitation_note`: how old the invitation is and when its code expires."""
    for admin in admins:
        admin.invitation_note = ""
        if admin.admin_status != "pending":
            continue
        membership = pending_membership(admin)
        if membership is None:
            continue
        days = (timezone.now() - membership.created_at).days
        invited = "Invited today" if days < 1 else f"Invited {days} day{'' if days == 1 else 's'} ago"
        code = latest_code(membership)
        if code is None:
            state = "no working code, resend it"
        elif code.used_at is not None or code.expires_at <= timezone.now():
            state = "code expired, resend it"
        elif code.attempts >= MAX_WRONG_TRIES:
            state = "code locked, resend it"
        else:
            state = f"code expires {_display_time(code.expires_at)}"
        if not admin.organization.is_active:
            state = "activate the organization to resend"
        admin.invitation_note = f"{invited} · {state}"
    return admins


def organization_figures(viewer, organization):
    """Live counts for one organization, using the same rules as the platform overview.

    Admins are counted from the same list the Admin table uses, so the two numbers always agree.
    Returns counts only: no employee-level monitoring data.
    """
    cutoff = timezone.now() - timedelta(seconds=settings.DEVICE_ONLINE_SECONDS)
    admins = platform_admins(viewer).filter(organization=organization).aggregate(
        total=Count("pk"),
        active=Count("pk", filter=Q(admin_status="active")),
        pending=Count("pk", filter=Q(admin_status="pending")),
        inactive=Count("pk", filter=Q(admin_status="inactive")),
    )
    devices = Device.objects.filter(organization=organization, is_active=True)
    employee_count = User.objects.filter(organization=organization, role=Role.EMPLOYEE).count()
    device_count = devices.count()
    online_count = devices.filter(last_seen_at__gte=cutoff).count()
    now = timezone.now()
    stale_before = now - timedelta(days=INVITATION_STALE_DAYS)
    stale_days = 0
    old_invitations = platform_admins(viewer).filter(
        organization=organization, admin_status="pending", invited_at__lt=stale_before
    )
    for invited_at in old_invitations.values_list("invited_at", flat=True):
        stale_days = max(stale_days, (now - invited_at).days, INVITATION_STALE_DAYS)
    reasons = attention_reasons(admins["active"], stale_days, employee_count, device_count, online_count) if organization.is_active else []
    return {
        "attention": reasons,
        "admin_total": admins["total"],
        "admin_active": admins["active"],
        "admin_pending": admins["pending"],
        "admin_inactive": admins["inactive"],
        "employee_count": employee_count,
        "device_count": device_count,
        "online_count": online_count,
        "updated_label": _display_time(timezone.now()),
    }


def create_organization(actor, name):
    with transaction.atomic():
        organization = Organization.objects.create(name=name)
        record_event(actor, "organization.created", organization=organization, target=organization)
    return organization


def create_customer(actor, name, admin_email, admin_full_name, request):
    """Create an organization and invite its first Admin, or neither. Returns (organization, email_sent).

    The email is sent after the transaction, so a mail problem never undoes the new customer.
    """
    with transaction.atomic():
        organization = create_organization(actor, name)
        _, membership, code = open_invitation(actor, organization, admin_email, admin_full_name, Role.ADMIN)
    return organization, send_activation_code(request, membership, code)


def rename_organization(actor, organization, name):
    """Change an organization's name. Does nothing if the name is the same."""
    if Organization.objects.get(pk=organization.pk).name == name:
        return
    with transaction.atomic():
        organization.name = name
        organization.save(update_fields=["name"])
        record_event(actor, "organization.updated", organization=organization, target=organization)


def set_organization_active(actor, organization, active):
    """Activate or deactivate an organization and tell its Admins. Does nothing if nothing changes."""
    if organization.is_active == active:
        return
    with transaction.atomic():
        organization.is_active = active
        organization.save(update_fields=["is_active"])
        action = "organization.activated" if active else "organization.deactivated"
        record_event(actor, action, organization=organization, target=organization)
    send_organization_notice(organization, active)


def set_organization_admin_active(actor, admin, active):
    """Super Admin: turn an Admin's account on or off. Nothing is deleted.

    An invitation that is still pending cannot be switched here, and a removed Admin must be invited again.
    """
    latest = admin.memberships.filter(role=Role.ADMIN).order_by("-created_at", "-pk").first()
    if latest is not None and latest.status == MembershipStatus.PENDING:
        raise ValueError("This Admin has not activated the invitation yet.")
    if active and latest is not None and latest.status == MembershipStatus.ENDED:
        raise ValueError("This Admin was removed. Invite them again instead.")
    changed = admin.is_active != active
    set_user_active(actor, admin, active)
    if changed:
        change = "turned on again" if active else "turned off"
        send_account_notice(admin, [admin.email], f"Your Admin account was {change}.")


def update_organization_admin(actor, admin, email, full_name):
    """Super Admin: change an Admin's name and email. The email must not be used by another account in the organization."""
    if actor.role != Role.SUPER_ADMIN or admin.role != Role.ADMIN or admin.organization_id is None:
        raise PermissionDenied
    if User.objects.filter(email=email, organization_id=admin.organization_id).exclude(pk=admin.pk).exists():
        raise ValueError("Another account in this organization already uses this email.")
    if User.objects.filter(email=email, role=Role.SUPER_ADMIN).exists():
        raise ValueError("This email cannot be used.")
    old_email, old_name = admin.email, admin.full_name
    changes = []
    if email != old_email:
        changes.append("The sign-in email of your Admin account was changed.")
    if full_name != old_name:
        changes.append("The name on your Admin account was changed.")
    with transaction.atomic():
        admin.email = email
        admin.full_name = full_name
        admin.save(update_fields=["email", "full_name"])
        if email != old_email:
            # A code already sent to the old address must not open this account.
            ActivationCode.objects.filter(membership__user=admin, used_at__isnull=True).delete()
        record_event(actor, "admin.updated", organization=admin.organization, target=admin)
    # Someone who never set a password has no account to protect. A deactivated Admin still has one.
    # A changed address is told at both the old and the new one, so the owner hears about it either way.
    if changes and admin.has_usable_password():
        send_account_notice(admin, sorted({old_email, email}), " ".join(changes))
