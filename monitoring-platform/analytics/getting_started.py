"""The Getting started checklist on a new organization's dashboard. Every step is read from real data."""
from django.urls import reverse

from accounts.models import Role, User
from analytics.models import ActivityDaily
from devices.models import Device
from monitoring.models import MonitoringEvent, MonitoringPolicy
from screenshots.models import ScreenshotPolicy


def has_data(organization):
    return (
        MonitoringEvent.objects.filter(organization=organization).exists()
        or ActivityDaily.objects.filter(organization=organization).exists()
    )


def checklist(organization):
    """The five steps, or None when the Admin hid the list or the organization already has data.

    The first data is the last step, so a list with every step done is never shown.
    """
    if organization.setup_checklist_hidden or has_data(organization):
        return None
    steps = [
        (
            "Confirm the time zone and working hours",
            MonitoringPolicy.objects.filter(organization=organization, reviewed=True).exists(),
            "Check hours",
            "policy_settings",
        ),
        (
            "Invite your people",
            User.objects.filter(organization=organization, role__in=(Role.EMPLOYEE, Role.MANAGER)).exists(),
            "Invite people",
            "person_bulk",
        ),
        (
            "Decide: screenshots on or off",
            ScreenshotPolicy.objects.filter(organization=organization, reviewed=True).exists(),
            "Choose",
            "screenshot_settings",
        ),
        (
            "Install WinAgent on the first PC",
            Device.objects.filter(organization=organization, is_active=True).exists(),
            "Set up a PC",
            "deployment",
        ),
        ("Receive the first activity", False, "Check PCs", "deployment"),
    ]
    rows = [{"label": label, "done": done, "button": button, "url": reverse(name)} for label, done, button, name in steps]
    return {"steps": rows, "done": sum(1 for row in rows if row["done"]), "total": len(rows)}
