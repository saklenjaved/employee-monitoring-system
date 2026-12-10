"""Plain emails that tell Admins about changes to their organization or account (SA7).

Send these after the change is saved. A mail problem is logged and never undoes the change.
"""
import logging

from django.conf import settings
from django.core.mail import send_mail

from accounts.models import Role, User

logger = logging.getLogger(__name__)

NOT_EXPECTED = "If you did not expect this, contact the platform administrator."


def send_organization_notice(organization, active):
    """Tell the organization's working Admins that it was activated or deactivated."""
    if active:
        subject = "Your organization was activated"
        change = f"{organization.name} was activated again. Its people can sign in."
    else:
        subject = "Your organization was deactivated"
        change = (
            f"{organization.name} was deactivated. Its people cannot sign in and no monitoring data is accepted."
        )
    admins = User.objects.filter(organization=organization, role=Role.ADMIN, is_active=True)
    # One message each, so Admins do not see one another's addresses.
    for email in admins.values_list("email", flat=True):
        _send(subject, change, email, organization)


def send_account_notice(admin, addresses, change):
    """Tell an Admin that someone else changed their account."""
    for email in addresses:
        _send("Your Admin account was changed", change, email, admin.organization)


def _send(subject, change, email, organization):
    body = f"Hello,\n\n{change}\n\n{NOT_EXPECTED}\n"
    try:
        send_mail(subject, body, settings.DEFAULT_FROM_EMAIL, [email])
    except Exception as error:
        # No traceback: a mail server's error text can quote the address.
        logger.error("notice email failed for organization %s (%s)", organization.pk, type(error).__name__)
