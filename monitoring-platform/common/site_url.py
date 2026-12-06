"""Web addresses for links in emails."""
from django.conf import settings


def public_url(request, path):
    """Full address of a page, for a link in an email.

    SITE_URL wins when it is set, so a link works from any device (for example an ngrok address in development).
    Without it, the address comes from the request, as before.
    """
    if settings.SITE_URL:
        return settings.SITE_URL.rstrip("/") + path
    return request.build_absolute_uri(path)
