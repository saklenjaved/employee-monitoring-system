"""Notifications that depend on time passing. Run by "manage.py send_notifications"."""
import logging
from datetime import timedelta

from django.urls import reverse
from django.utils import timezone

from accounts.models import Role, User
from devices.models import Device
from organizations.models import Organization

from .services import notify_admins

logger = logging.getLogger(__name__)

OFFLINE_AFTER = timedelta(hours=24)


def send_offline_notices(organization, now):
    """One notice for each connected PC that has been silent for more than 24 hours, once per silence."""
    devices = Device.objects.filter(
        organization=organization, is_active=True, user__is_active=True, user__organization=organization
    ).select_related("user")
    for device in devices:
        # A PC that never reported counts from the day it was registered.
        last_heard = device.last_seen_at or device.registered_at
        if now - last_heard <= OFFLINE_AFTER:
            continue
        notify_admins(
            organization,
            f"{device.user.full_name}'s PC {device.name} has been offline for more than 24 hours.",
            reverse("person_detail", args=[device.user_id]),
            dedupe_key=f"offline:{device.pk}:{int(last_heard.timestamp())}",
        )


def send_weekly_summary(organization, now):
    """Once a week: how many employees have never connected a PC. A PC that is only switched off counts as
    connected, unlike the dashboard's "no connected PC", so the words differ. Nothing is sent when all have."""
    employees = User.objects.filter(organization=organization, role=Role.EMPLOYEE, is_active=True)
    total = employees.count()
    connected = (
        Device.objects.filter(
            organization=organization, is_active=True, last_seen_at__isnull=False, user__in=employees
        )
        .values("user")
        .distinct()
        .count()
    )
    if total == connected:
        return
    year, week, _ = now.isocalendar()
    notify_admins(
        organization,
        f"Weekly setup summary: {total - connected} of {total} employees have not connected a PC yet.",
        reverse("deployment"),
        dedupe_key=f"weekly:{year}-{week}",
    )


def send_all(now=None):
    now = now or timezone.now()
    for organization in Organization.objects.filter(is_active=True):
        try:
            send_offline_notices(organization, now)
            send_weekly_summary(organization, now)
        except Exception:  # One organization's problem must not stop the notices for the others.
            logger.exception("scheduled notifications failed for organization %s", organization.pk)
