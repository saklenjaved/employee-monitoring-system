"""Organization management. Only the Super Admin may use these pages (PRD US-10).

The Super Admin works across all organizations by design, so these views do
not filter by a single organization. Every other role gets 403 Forbidden.
"""
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.db.models import Count, Q
from django.urls import reverse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.permissions import role_required
from accounts.models import Role, User
from accounts.services import create_organization_admin, platform_admins, resend_invite
from common.listing import Column, Filter, build_listing

from .forms import AdminAccountForm, AdminEditForm, OrganizationForm
from .models import Organization
from .services import (
    create_organization,
    organization_figures,
    set_organization_active,
    set_organization_admin_active,
    update_organization_admin,
)


ADMIN_COLUMNS = (
    Column("Name", "name", "full_name", True),
    Column("Email", "email", "email", True),
    Column("Organization", "organization", "organization__name", True),
    Column("Status", "status", "admin_status"),
    Column("Created", "created", "date_joined"),
)
ADMIN_STATUS_CHOICES = [("active", "Active"), ("pending", "Pending"), ("inactive", "Inactive")]


@role_required(Role.SUPER_ADMIN)
def admin_list(request):
    """Every Admin account across all organizations, with search and filters."""
    organization_choices = [(str(org.pk), org.name) for org in Organization.objects.order_by("name")]
    listing = build_listing(
        request,
        platform_admins(request.user),
        ADMIN_COLUMNS,
        search_fields=("full_name", "email", "organization__name"),
        filters=(
            Filter("status", "Status", ADMIN_STATUS_CHOICES, lambda rows, value: rows.filter(admin_status=value)),
            Filter(
                "organization", "Organization", organization_choices, lambda rows, value: rows.filter(organization_id=value)
            ),
        ),
        default_sort="created",
        default_descending=True,
    )
    return render(request, "organizations/admin_list.html", {"listing": listing, "organizations_url": reverse("organization_list")})


@role_required(Role.SUPER_ADMIN)
def organization_list(request):
    organizations = Organization.objects.annotate(
        admin_count=Count("users", filter=Q(users__role=Role.ADMIN), distinct=True),
        employee_count=Count("users", filter=Q(users__role=Role.EMPLOYEE), distinct=True),
        device_count=Count("devices", filter=Q(devices__is_active=True), distinct=True),
        online_count=Count(
            "devices",
            filter=Q(devices__is_active=True, devices__last_seen_at__gte=timezone.now() - timedelta(seconds=settings.DEVICE_ONLINE_SECONDS)),
            distinct=True,
        ),
    ).order_by("name")
    return render(
        request,
        "organizations/list.html",
        {"organizations": organizations, "new_organization_url": reverse("organization_create")},
    )


@role_required(Role.SUPER_ADMIN)
def organization_detail(request, pk):
    """One organization, its live figures and its Admin accounts."""
    organization = get_object_or_404(Organization, pk=pk)
    admins = platform_admins(request.user).filter(organization=organization).order_by("full_name", "pk")
    context = {
        "organization": organization,
        "admins": admins,
        "figures": organization_figures(request.user, organization),
    }
    return render(request, "organizations/detail.html", context)


@role_required(Role.SUPER_ADMIN)
def organization_figures_panel(request, pk):
    """The live figures on the detail page. The page asks for this again every 30 seconds (htmx)."""
    organization = get_object_or_404(Organization, pk=pk)
    return render(
        request,
        "organizations/_figures.html",
        {"organization": organization, "figures": organization_figures(request.user, organization)},
    )


@role_required(Role.SUPER_ADMIN)
def organization_create(request):
    form = OrganizationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        organization = create_organization(request.user, form.cleaned_data["name"])
        messages.success(request, f"Organization '{organization.name}' created. Add its first Admin below.")
        return redirect("organization_detail", pk=organization.pk)
    return render(request, "organizations/create.html", {"form": form})


@role_required(Role.SUPER_ADMIN)
@require_POST
def organization_set_active(request, pk):
    organization = get_object_or_404(Organization, pk=pk)
    active = request.POST.get("active") == "1"
    set_organization_active(request.user, organization, active)
    state = "activated" if active else "deactivated"
    messages.success(request, f"Organization '{organization.name}' {state}.")
    # The detail page stays on screen: it shows the new status straight away. Only a fixed value is accepted,
    # so this can never send the user to another address.
    if request.POST.get("next") == "detail":
        return redirect("organization_detail", pk=organization.pk)
    return redirect("organization_list")


@role_required(Role.SUPER_ADMIN)
def organization_admin_create(request, pk):
    organization = get_object_or_404(Organization, pk=pk)
    form = AdminAccountForm(organization, request.POST or None)
    if request.method == "POST" and form.is_valid():
        user, email_sent = create_organization_admin(
            request.user,
            organization,
            form.cleaned_data["email"],
            form.cleaned_data["full_name"],
            request,
        )
        if email_sent:
            messages.success(request, f"Admin invitation created. An activation code was emailed to {user.email}.")
        else:
            messages.warning(
                request,
                f"Admin invitation for {user.email} was created, but the email could not be sent. The server log shows the reason. Send a new code.",
            )
        return redirect("organization_detail", pk=organization.pk)
    return render(request, "organizations/admin_create.html", {"form": form, "organization": organization})


def _back_to_organization(admin):
    """Admins are managed on their organization's page. An Admin with no organization goes to the Admins list."""
    if admin.organization_id:
        return redirect("organization_detail", pk=admin.organization_id)
    return redirect("admin_list")


@role_required(Role.SUPER_ADMIN)
@require_POST
def organization_admin_resend_invite(request, pk):
    user = get_object_or_404(User, pk=pk, role=Role.ADMIN)
    try:
        sent = resend_invite(request.user, user, request)
    except ValueError as error:
        messages.error(request, str(error))
    else:
        if sent:
            messages.success(request, f"A new activation code was emailed to {user.email}. The older code no longer works.")
        else:
            messages.warning(request, f"The activation code for {user.email} could not be sent. The server log shows the reason. Try again later.")
    return _back_to_organization(user)


@role_required(Role.SUPER_ADMIN)
@require_POST
def organization_admin_set_active(request, pk):
    user = get_object_or_404(User, pk=pk, role=Role.ADMIN)
    active = request.POST.get("active") == "1"
    try:
        set_organization_admin_active(request.user, user, active)
    except ValueError as error:
        messages.error(request, str(error))
    else:
        state = "activated" if active else "deactivated"
        messages.success(request, f"Admin {user.email} {state}.")
    # Admins are managed on their organization's page, so that is where the Super Admin stays.
    return _back_to_organization(user)


@role_required(Role.SUPER_ADMIN)
def organization_admin_edit(request, pk):
    """Super Admin: an Admin's name and email, pre-filled from the account."""
    admin = get_object_or_404(platform_admins(request.user), pk=pk)
    form = AdminEditForm(admin, request.POST or None, initial={"email": admin.email, "full_name": admin.full_name})
    if request.method == "POST" and form.is_valid():
        try:
            update_organization_admin(request.user, admin, form.cleaned_data["email"], form.cleaned_data["full_name"])
        except ValueError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, f"Admin {admin.email} was updated.")
            return _back_to_organization(admin)
    return render(request, "organizations/admin_edit.html", {"admin": admin, "form": form})
