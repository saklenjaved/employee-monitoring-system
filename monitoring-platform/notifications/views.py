from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from accounts.permissions import role_required
from common.listing import Column, build_listing

from . import services
from .context_processors import NOTIFIED_ROLES
from .models import Notification

COLUMNS = (Column("Message"), Column("When", "when", "created_at"))


@role_required(*NOTIFIED_ROLES)
def notification_list(request):
    """The signed-in person's own notifications."""
    rows = Notification.objects.filter(recipient=request.user, organization=request.user.organization)
    listing = build_listing(
        request, rows, COLUMNS, search_fields=("message",), default_sort="when", default_descending=True
    )
    return render(request, "notifications/list.html", {"listing": listing})


@role_required(*NOTIFIED_ROLES)
def notification_open(request, pk):
    """Go to the page a notification is about. The path was set by the server when it was created."""
    notification = services.open_for(request.user, pk)
    if notification is None:
        raise Http404
    return redirect(notification.path)


@role_required(*NOTIFIED_ROLES)
@require_POST
def notification_read_all(request):
    services.mark_all_read(request.user)
    return redirect("notification_list")
