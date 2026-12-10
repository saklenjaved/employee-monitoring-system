"""Organization management. Only the Super Admin may use these pages (PRD US-10).

The Super Admin works across all organizations by design, so these views do
not filter by a single organization. Every other role gets 403 Forbidden.
"""
from datetime import timedelta

from django.conf import settings
from django.contrib import messages
from django.db import IntegrityError
from django.http import HttpResponseBadRequest
from django.db.models import Count, F, Q
from django.urls import reverse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.permissions import role_required
from accounts.models import Role, User
from accounts.services import create_organization_admin, platform_admins, resend_invite
from common.listing import Column, Filter, build_listing

from .forms import (
    AdminAccountForm,
    AdminEditForm,
    NewCustomerForm,
    OrganizationForm,
    PickOrganizationAdminForm,
)
from .models import Organization
from .services import (
    add_invitation_notes,
    create_customer,
    organization_figures,
    rename_organization,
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


ORGANIZATION_COLUMNS = (
    Column("Name", "name", "name", True),
    Column("Status", "status", "is_active"),
    Column("Admins", "admins", "admin_count"),
    Column("PCs online", "online", "online_count"),
    Column("Actions"),
)
ORGANIZATION_STATUS_CHOICES = [("active", "Active"), ("deactivated", "Deactivated")]
PC_CHOICES = [("offline", "Some PCs offline"), ("none", "No PC connected")]


def _filter_by_pcs(rows, value):
    if value == "none":
        return rows.filter(device_count=0)
    return rows.filter(online_count__lt=F("device_count"))


@role_required(Role.SUPER_ADMIN)
def organization_list(request):
    cutoff = timezone.now() - timedelta(seconds=settings.DEVICE_ONLINE_SECONDS)
    organizations = Organization.objects.annotate(
        admin_count=Count("users", filter=Q(users__role=Role.ADMIN), distinct=True),
        employee_count=Count("users", filter=Q(users__role=Role.EMPLOYEE), distinct=True),
        device_count=Count("devices", filter=Q(devices__is_active=True), distinct=True),
        online_count=Count(
            "devices",
            filter=Q(devices__is_active=True, devices__last_seen_at__gte=cutoff),
            distinct=True,
        ),
    ).order_by("name")
    listing = build_listing(
        request,
        organizations,
        ORGANIZATION_COLUMNS,
        search_fields=("name",),
        filters=(
            Filter(
                "status",
                "Status",
                ORGANIZATION_STATUS_CHOICES,
                lambda rows, value: rows.filter(is_active=value == "active"),
            ),
            Filter("pcs", "PCs", PC_CHOICES, _filter_by_pcs),
        ),
        default_sort="name",
    )
    return render(
        request,
        "organizations/list.html",
        {"listing": listing, "new_organization_url": reverse("organization_create")},
    )


@role_required(Role.SUPER_ADMIN)
def organization_detail(request, pk):
    """One organization, its live figures and its Admin accounts."""
    organization = get_object_or_404(Organization, pk=pk)
    admins = platform_admins(request.user).filter(organization=organization).order_by("full_name", "pk")
    admins = add_invitation_notes(list(admins))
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
    """A new customer: the organization and its first Admin invitation, saved together."""
    form = NewCustomerForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            organization, email_sent = create_customer(
                request.user, data["name"], data["admin_email"], data["admin_full_name"], request
            )
        except ValueError as error:
            form.add_error(None, str(error))
        except IntegrityError:  # another request took the name after the form was checked
            form.add_error("name", "An organization with this name already exists.")
        else:
            _report_invitation(request, data["admin_email"], email_sent, f"Organization '{organization.name}' created. ")
            return redirect("organization_detail", pk=organization.pk)
    return render(request, "organizations/create.html", {"form": form})


@role_required(Role.SUPER_ADMIN)
def organization_edit(request, pk):
    """Rename an organization."""
    organization = get_object_or_404(Organization, pk=pk)
    current_name = organization.name
    form = OrganizationForm(request.POST or None, instance=organization)
    if request.method == "POST" and form.is_valid():
        try:
            rename_organization(request.user, organization, form.cleaned_data["name"])
        except IntegrityError:
            form.add_error("name", "An organization with this name already exists.")
        else:
            messages.success(request, f"Organization saved as '{organization.name}'.")
            return redirect("organization_detail", pk=organization.pk)
    return render(
        request,
        "organizations/edit.html",
        {"organization": organization, "current_name": current_name, "form": form},
    )


def _report_invitation(request, email, email_sent, prefix=""):
    """The toast after an Admin invitation is created."""
    if email_sent:
        messages.success(request, f"{prefix}An activation code was emailed to {email}.")
    else:
        messages.warning(
            request,
            f"{prefix}The invitation for {email} was created, but the email could not be sent. "
            "Use Resend invitation to send a new code.",
        )


@role_required(Role.SUPER_ADMIN)
def admin_new(request):
    """Add an Admin from the Admins list: choose the organization on the form."""
    form = PickOrganizationAdminForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            user, email_sent = create_organization_admin(
                request.user, data["organization"], data["email"], data["full_name"], request
            )
        except ValueError as error:
            form.add_error(None, str(error))
        except IntegrityError:  # the same form was sent twice
            form.add_error("email", "An account with this email already exists in this organization.")
        else:
            _report_invitation(request, user.email, email_sent)
            return redirect("organization_detail", pk=data["organization"].pk)
    return render(request, "organizations/admin_create.html", {"form": form})


@role_required(Role.SUPER_ADMIN)
@require_POST
def organization_set_active(request, pk):
    organization = get_object_or_404(Organization, pk=pk)
    if request.POST.get("active") not in ("0", "1"):
        return HttpResponseBadRequest("Choose activate or deactivate.")
    active = request.POST["active"] == "1"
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
    if not organization.is_active:
        messages.error(request, "Activate this organization before you add an Admin.")
        return redirect("organization_detail", pk=organization.pk)
    form = AdminAccountForm(organization, request.POST or None)
    if request.method == "POST" and form.is_valid():
        try:
            user, email_sent = create_organization_admin(
                request.user,
                organization,
                form.cleaned_data["email"],
                form.cleaned_data["full_name"],
                request,
            )
        except ValueError as error:
            form.add_error(None, str(error))
        except IntegrityError:  # the same form was sent twice
            form.add_error("email", "An account with this email already exists in this organization.")
        else:
            _report_invitation(request, user.email, email_sent)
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
            messages.warning(request, f"The activation code for {user.email} could not be sent. Try again later.")
    return _back_to_organization(user)


@role_required(Role.SUPER_ADMIN)
@require_POST
def organization_admin_set_active(request, pk):
    user = get_object_or_404(User, pk=pk, role=Role.ADMIN)
    if request.POST.get("active") not in ("0", "1"):
        return HttpResponseBadRequest("Choose activate or deactivate.")
    active = request.POST["active"] == "1"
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
        old_email = admin.email
        try:
            update_organization_admin(request.user, admin, form.cleaned_data["email"], form.cleaned_data["full_name"])
        except ValueError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, f"Admin {admin.email} was updated.")
            if admin.admin_status == "pending" and admin.email != old_email:
                messages.warning(request, "The old code no longer works. Use Resend invitation to email a new one.")
            return _back_to_organization(admin)
    return render(request, "organizations/admin_edit.html", {"admin": admin, "form": form})
