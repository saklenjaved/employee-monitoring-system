from functools import wraps
from urllib.parse import urlsplit

from django.conf import settings
from django.contrib.auth import logout
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import resolve_url

from . import signout


def sign_in_redirect(request):
    """Send the visitor to the sign-in page.

    A normal request gets a 302. A background refresh (HTMX) would swap the sign-in page into the
    panel, so it gets an HX-Redirect header instead and the browser loads the sign-in page in full.
    Only the page path is kept in `next`: the query string can hold search text the user typed.
    For HTMX, `next` is the page the user is on, not the panel that was being refreshed.
    """
    if not request.headers.get("HX-Request"):
        return redirect_to_login(request.path)
    page = _current_page_path(request)
    in_place = HttpResponse("")
    in_place["HX-Redirect"] = redirect_to_login(page)["Location"] if page else resolve_url(settings.LOGIN_URL)
    return in_place


def _current_page_path(request):
    """The path of the page that sent an HTMX request, or "" if the browser did not say.

    The header comes from the client, so only the path is used: no host, no query, one leading slash.
    """
    try:
        path = urlsplit(request.headers.get("HX-Current-URL", "")).path
    except ValueError:
        return ""
    # A very long path would make Django refuse the redirect and answer with an error instead.
    if not path.startswith("/") or len(path) > 2000:
        return ""
    return "/" + path.lstrip("/")


def role_required(*roles):
    """Protect a view. The check runs on the server for every request.

    - Not logged in: send to the login page.
    - Account belongs to a deactivated organization: log out and send to login.
    - Role not in `roles`: 403 Forbidden. With no roles given, any logged-in role passes.
    """

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            user = request.user
            if not user.is_authenticated:
                return sign_in_redirect(request)
            if user.organization_id and not user.organization.is_active:
                logout(request)
                signout.remember(request, signout.ORGANIZATION)
                return sign_in_redirect(request)
            if roles and user.role not in roles:
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorator
