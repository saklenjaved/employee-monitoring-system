from django.conf import settings
from django.contrib.auth import SESSION_KEY, logout
from django.http import HttpResponse
from django.shortcuts import redirect, resolve_url

from . import signout
from .models import Membership, MembershipStatus, Role


class MembershipMiddleware:
    """Find the organization membership of the signed-in user, and sign out anyone without one.

    A non-Super-Admin user may only work in the organization of their active membership.
    If that membership is gone (removed or transferred), the next request signs them out.
    The Super Admin has no membership and is not affected.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self._respond(request)
        signout.update_cookie(request, response)
        return response

    def _respond(self, request):
        request.membership = None
        # Read before request.user: Django empties the session itself when the password has changed.
        signed_in_as = request.session.get(SESSION_KEY)
        user = getattr(request, "user", None)
        if signed_in_as and user is not None and not user.is_authenticated:
            # Django no longer accepts this session: the account is off, or its password changed.
            request.session.flush()
            signout.remember(request, signout.reason_for(signed_in_as))
        if user is not None and user.is_authenticated and user.role != Role.SUPER_ADMIN:
            request.membership = (
                Membership.objects.filter(user=user, status=MembershipStatus.ACTIVE)
                .select_related("organization")
                .first()
            )
            if request.membership is None:
                reason = signout.reason_for(user.pk)
                logout(request)
                # An active account with no membership has lost its access too.
                signout.remember(request, signout.ACCESS if reason == signout.SIGNED_OUT else reason)
                if request.headers.get("HX-Request"):
                    # A background refresh must not swap the sign-in page into a panel.
                    in_place = HttpResponse("")
                    in_place["HX-Redirect"] = resolve_url(settings.LOGIN_URL)
                    return in_place
                return redirect(settings.LOGIN_URL)
        return self.get_response(request)
