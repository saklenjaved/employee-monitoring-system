"""Creating notifications. Other apps call these functions; this file imports none of them."""
import logging

from django.conf import settings
from django.core.mail import send_mail
from django.db import IntegrityError, transaction
from django.utils import timezone

from accounts.models import Role, User
from common.site_url import public_url

from .models import Notification

logger = logging.getLogger(__name__)


def notify(recipient, message, path, dedupe_key="", request=None):
    """Tell one person something: save it, and email it once the surrounding change is saved.

    Does nothing for an inactive account or organization, or when this event was already sent.
    """
    # A PC name comes from the PC itself. A line break in it would stop the email from being sent.
    message = " ".join(message.split())
    organization = recipient.organization
    if organization is None or not organization.is_active or not recipient.is_active:
        return None
    if dedupe_key and Notification.objects.filter(recipient=recipient, dedupe_key=dedupe_key).exists():
        return None
    try:
        with transaction.atomic():
            notification = Notification.objects.create(
                organization=organization,
                recipient=recipient,
                message=message[:300],
                path=path,
                dedupe_key=dedupe_key,
            )
    except IntegrityError:  # the same event arrived twice at the same moment
        return None
    # Without SITE_URL or a request there is no trustworthy address, so the email has no link.
    link = public_url(request, path) if settings.SITE_URL or request else ""
    transaction.on_commit(lambda: _email(notification, link))
    return notification


def notify_admins(organization, message, path, dedupe_key="", request=None, except_user=None):
    """Tell every active Admin of this organization."""
    admins = User.objects.filter(organization=organization, role=Role.ADMIN, is_active=True)
    for admin in admins:
        if except_user is None or admin.pk != except_user.pk:
            notify(admin, message, path, dedupe_key=dedupe_key, request=request)


def _email(notification, link):
    body = notification.message + (f"\n\nOpen: {link}" if link else "\n\nSign in to see it.")
    try:
        send_mail(notification.message, body, settings.DEFAULT_FROM_EMAIL, [notification.recipient.email])
    except Exception as error:  # A mail problem must not undo the action that caused the notification.
        # The error text can hold the address or the subject, so only its type is logged.
        logger.error("notification email failed for notification %s (%s)", notification.pk, type(error).__name__)


def unread_for(user):
    return Notification.objects.filter(recipient=user, organization=user.organization, read_at__isnull=True)


def open_for(user, pk):
    """Mark one of this person's notifications read and return it, or None when it is not theirs."""
    notification = Notification.objects.filter(pk=pk, recipient=user, organization=user.organization).first()
    if notification is not None and notification.read_at is None:
        notification.read_at = timezone.now()
        notification.save(update_fields=["read_at"])
    return notification


def mark_all_read(user):
    unread_for(user).update(read_at=timezone.now())
