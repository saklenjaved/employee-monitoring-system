"""Why the system signed someone out, so the sign-in page can say it (X5).

The reason is kept in its own signed cookie, not in the session. A page often has several requests in
flight when a session ends, and a late one deletes the session cookie (UX-399). The signature means a
link, a form or an edited cookie cannot choose the message.
"""
from django.conf import settings

from .models import User

COOKIE = "signed_out_reason"
SALT = "accounts.signout"

ORGANIZATION = "organization"
ACCESS = "access"
SIGNED_OUT = "signed_out"

MESSAGES = {
    ORGANIZATION: "You were signed out because your organization is deactivated. Contact your administrator.",
    ACCESS: "You were signed out because your access to this organization ended. Contact your administrator.",
    SIGNED_OUT: "You were signed out. Sign in again to continue.",
}


def reason_for(user_id):
    """The reason the account with this ID can no longer use its session."""
    user = User.objects.filter(pk=user_id).select_related("organization").first()
    if user is None:
        return ACCESS
    if user.organization_id and not user.organization.is_active:
        return ORGANIZATION
    # The Super Admin has no organization, so "your access to this organization ended" would be wrong.
    if not user.is_active and user.organization_id:
        return ACCESS
    return SIGNED_OUT


def remember(request, reason):
    """Note the reason on this request. The middleware writes it to the cookie of the response."""
    request.signed_out_reason = reason


def forget(request):
    """Remove the reason: it has been shown, or the person has signed in again."""
    request.signed_out_reason = ""


def take_message(request):
    """The text to show on the sign-in page, or "". It is shown once."""
    reason = getattr(request, "signed_out_reason", None)
    if reason is None:
        reason = request.get_signed_cookie(COOKIE, default="", salt=SALT)
    if reason:
        forget(request)
    return MESSAGES.get(reason, "")


def update_cookie(request, response):
    reason = getattr(request, "signed_out_reason", None)
    if reason:
        response.set_signed_cookie(
            COOKIE, reason, salt=SALT, max_age=settings.SESSION_COOKIE_AGE,
            secure=settings.SESSION_COOKIE_SECURE, httponly=True, samesite="Lax",
        )
    elif reason == "":
        response.delete_cookie(COOKIE, samesite="Lax")
