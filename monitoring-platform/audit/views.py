"""The audit log page. Admins see their own organization; the Super Admin sees every organization.

Audit entries can never be changed or deleted from this page, by any role. (Decision 2026-12-06: removal will
be a system-run purge after a retention period, DEC-19. Until it exists, nothing is removed.)

Times are stored in UTC. They are converted to settings.DISPLAY_TIMEZONE once, here, when the page is built.
"""
import csv
from datetime import date, datetime, time, timedelta
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db.models import Case, CharField, F, Q, Value, When
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import render
from django.utils import timezone
from django.utils.timesince import timesince

from accounts.permissions import role_required
from accounts.models import Role
from common.listing import Column, Filter, build_listing
from organizations.models import Organization

from .models import AuditDeletion, AuditLog
from .services import record_event

DISPLAY_ZONE = ZoneInfo(settings.DISPLAY_TIMEZONE)

ADMIN_COLUMNS = (
    Column("When", "when", "created_at"),
    Column("Who", "who", "actor_email", True),
    Column("Action", "action", "action", True),
    Column("Record"),
    Column("Detail"),
)
SUPER_ADMIN_COLUMNS = (
    Column("When", "when", "created_at"),
    Column("Who", "who", "actor_email", True),
    Column("Action", "action", "action", True),
    Column("Organization", "organization", "organization__name", True),
    Column("Record"),
    Column("Detail"),
)

# Actions about access, passwords, devices or sensitive screenshot access.
SECURITY_ACTIONS = (
    "user.password_changed",
    "user.password_changed_in_admin",
    "user.activated",
    "monitoring_pin.locked",
    "monitoring_pin.set",
    "device.revoked",
    "screenshot.viewed",
    "screenshot.downloaded",
    "membership.transfer_requested",
)

def entries_for(viewer):
    """The audit entries `viewer` may see: their own organization for an Admin, all for the Super Admin."""
    if viewer.role == Role.SUPER_ADMIN:
        return AuditLog.objects.all()
    if viewer.role == Role.ADMIN:
        return AuditLog.objects.filter(organization=viewer.organization)
    return AuditLog.objects.none()


def _date_range(request):
    """(start, end, error) for the From and To dates, in the display time zone. End is exclusive."""
    raw_from = request.GET.get("from", "").strip()
    raw_to = request.GET.get("to", "").strip()
    try:
        start = datetime.combine(date.fromisoformat(raw_from), time.min, tzinfo=DISPLAY_ZONE) if raw_from else None
        end = (
            datetime.combine(date.fromisoformat(raw_to) + timedelta(days=1), time.min, tzinfo=DISPLAY_ZONE)
            if raw_to
            else None
        )
    except ValueError:
        return None, None, "Enter the dates as YYYY-MM-DD."
    if start and end and start >= end:
        return None, None, "The From date must be on or before the To date."
    return start, end, ""


def action_label(action):
    """A readable name for an action code: "membership.invited" becomes "Membership invited"."""
    words = action.replace(".", " ").replace("_", " ").strip()
    return words[:1].upper() + words[1:]


FORMER_USER = "Former user"


_GONE = Q(actor__isnull=True) & ~Q(actor_email="")  # entries whose account was deleted


def who_label(entry, viewer):
    """The User column text. An Admin sees a Super Admin's name only, never their email (UX-70)."""
    if viewer.role != Role.SUPER_ADMIN and not entry.actor_id and entry.actor_email:
        return FORMER_USER  # the account is gone, so its role is unknown and the email stays hidden
    if entry.actor_id and entry.actor.role == Role.SUPER_ADMIN and viewer.role != Role.SUPER_ADMIN:
        return entry.actor.full_name.strip() or "Platform administrator"
    return entry.actor_email or "System"


def target_names(entries, viewer):
    """{(target_type, target_id): name} for the people and organizations on one page of entries.

    Only names are shown, never an internal number (UX-124). An Admin sees a name only for a person who is
    in their own organization now, or their own organization. Anything else gets no name.
    """
    def is_number(text):
        # Plain ASCII digits of a sane length only: a huge or odd value must not crash the page.
        return text.isascii() and text.isdigit() and len(text) <= 18

    user_ids = {int(e.target_id) for e in entries if e.target_type == "accounts.User" and is_number(e.target_id)}
    org_ids = {int(e.target_id) for e in entries if e.target_type == "organizations.Organization" and is_number(e.target_id)}
    if viewer.role != Role.SUPER_ADMIN and not viewer.organization_id:
        return {}  # an Admin without an organization gets no names
    users = get_user_model().objects.filter(pk__in=user_ids)
    organizations = Organization.objects.filter(pk__in=org_ids)
    if viewer.role != Role.SUPER_ADMIN:
        users = users.filter(organization=viewer.organization)
        organizations = organizations.filter(pk=viewer.organization_id)
    names = {("accounts.User", str(u.pk)): u.full_name.strip() for u in users}
    names.update({("organizations.Organization", str(o.pk)): o.name for o in organizations})
    return names


def _show(entry, viewer, names=None):
    """Adds the display values to one entry. The conversion to the display time zone happens only here."""
    entry.who = who_label(entry, viewer)
    local = entry.created_at.astimezone(DISPLAY_ZONE)
    entry.local_date = f"{local.day} {local:%b %Y}"  # 19 Nov 2026
    entry.local_time = local.strftime("%I:%M %p")  # 02:45 PM
    entry.ago = timesince(entry.created_at).split(",")[0]  # 5 minutes
    entry.action_label = action_label(entry.action)
    entry.target_name = (names or {}).get((entry.target_type, entry.target_id), "")
    return entry


def _build_listing(request, viewer):
    """The filtered, searched and sorted entries for `request.GET`. Returns (listing, visible, date_error).

    The list page is the only caller. `visible` is the viewer's whole log, before any filter.
    """
    visible = entries_for(viewer)
    start, end, date_error = _date_range(request)
    entries = visible.select_related("organization", "actor")
    search_fields = ("action", "actor_email", "target_id", "detail")
    if viewer.role != Role.SUPER_ADMIN:
        # An Admin must not find a Super Admin by email, so those emails are blanked for the search.
        entries = entries.annotate(
            searchable_email=Case(
                When(Q(actor__role=Role.SUPER_ADMIN) | _GONE, then=Value("")),
                default=F("actor_email"),
                output_field=CharField(),
            )
        )
        search_fields = ("action", "searchable_email", "target_id", "detail", "actor__full_name")
        # Sort by what the Admin sees (the name for a Super Admin), so the order does not leak the email.
        entries = entries.annotate(
            who_sort=Case(
                When(_GONE, then=Value(FORMER_USER)),
                When(actor__role=Role.SUPER_ADMIN, then=F("actor__full_name")),
                default=F("actor_email"),
                output_field=CharField(),
            )
        )
    if start:
        entries = entries.filter(created_at__gte=start)
    if end:
        entries = entries.filter(created_at__lt=end)

    actions = [(action, action_label(action)) for action in visible.values_list("action", flat=True).distinct().order_by("action")]
    filters = [
        Filter("action", "Action", actions, lambda rows, value: rows.filter(action=value)),
    ]
    columns = tuple(Column("Who", "who", "who_sort", True) if c.key == "who" else c for c in ADMIN_COLUMNS)
    if viewer.role == Role.SUPER_ADMIN:
        columns = SUPER_ADMIN_COLUMNS
        organizations = [(str(org.pk), org.name) for org in Organization.objects.order_by("name")]
        filters.append(
            Filter("organization", "Organization", organizations, lambda rows, value: rows.filter(organization_id=value))
        )
    listing = build_listing(
        request,
        entries,
        columns,
        search_fields=search_fields,
        filters=filters,
        default_sort="when",
        default_descending=True,
    )
    return listing, visible, date_error


@role_required(Role.ADMIN, Role.SUPER_ADMIN)
def audit_log_list(request):
    viewer = request.user
    listing, visible, date_error = _build_listing(request, viewer)
    page = listing["page"]
    names = target_names(list(page.object_list), viewer)
    page.object_list = [_show(entry, viewer, names) for entry in page.object_list]
    # The pager keeps the date range too, so the next page shows the same dates.
    dates = {key: value for key, value in (("from", request.GET.get("from", "")), ("to", request.GET.get("to", ""))) if value and not date_error}
    if dates:
        listing["querystring"] = f"{listing['querystring']}&{urlencode(dates)}" if listing["querystring"] else urlencode(dates)
    listing["filtered"] = listing["filtered"] or bool(dates)

    context = {
        "listing": listing,
        "total": visible.count(),
        "date_from": request.GET.get("from", ""),
        "date_to": request.GET.get("to", ""),
        "date_error": date_error,
        "zone_label": datetime.now(DISPLAY_ZONE).strftime("%Z"),
    }
    if viewer.role == Role.SUPER_ADMIN:
        # A read-only record of earlier removals. The log itself has no delete controls.
        deletions = list(AuditDeletion.objects.all()[:10])
        method_words = {"single": "One entry", "selected": "Selected entries", "matching": "All matching a filter"}
        for item in deletions:
            item.method_label = method_words.get(item.method, item.method)
            local = item.created_at.astimezone(DISPLAY_ZONE)
            item.local_when = f"{local.day} {local:%b %Y}, {local:%I:%M %p}"  # same format as the log
        context["deletions"] = deletions
    return render(request, "audit/log_list.html", context)


# Cells that start with these characters would run as a formula in a spreadsheet.
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")


def _csv_cell(value):
    """Text that a spreadsheet shows as text. A value that starts like a formula gets a quote in front."""
    text = str(value)
    return "'" + text if text.startswith(FORMULA_START) else text


def _export_header(with_organization, zone_label):
    names = [f"When ({zone_label})", "User"]
    if with_organization:
        names.append("Organization")
    return names + ["Action", "Record", "Detail"]


def _export_row(entry, with_organization, viewer):
    when = entry.created_at.astimezone(DISPLAY_ZONE).strftime("%Y-%m-%d %H:%M")
    cells = [when, who_label(entry, viewer)]
    if with_organization:
        cells.append(entry.organization.name if entry.organization else "Platform")
    target = f"{entry.target_type.split('.')[-1]} #{entry.target_id}" if entry.target_type else ""
    cells += [action_label(entry.action), target, entry.detail]
    return [_csv_cell(cell) for cell in cells]


@role_required(Role.ADMIN, Role.SUPER_ADMIN)
def audit_log_export(request):
    """Download the entries the page would list (same search, filters and dates) as CSV.

    Every matching row is included, not only the current page. The download is itself audited, with the
    number of rows and no other details.
    """
    viewer = request.user
    listing, _, date_error = _build_listing(request, viewer)
    if date_error:
        return HttpResponseBadRequest(date_error)
    with_organization = viewer.role == Role.SUPER_ADMIN
    entries = list(listing["rows"])
    zone_label = datetime.now(DISPLAY_ZONE).strftime("%Z")

    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = 'attachment; filename="audit-log.csv"'
    response["Cache-Control"] = "no-store"
    writer = csv.writer(response)
    writer.writerow(_export_header(with_organization, zone_label))
    for entry in entries:
        writer.writerow(_export_row(entry, with_organization, viewer))
    record_event(
        viewer,
        "audit_log.exported",
        organization=None if with_organization else viewer.organization,
        detail=f"{len(entries)} entries",
    )
    return response
