from accounts.models import Role

from .services import unread_for

# The roles that receive notifications. Others get no bell.
NOTIFIED_ROLES = (Role.ADMIN, Role.EMPLOYEE)


def unread_notifications(request):
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated or user.role not in NOTIFIED_ROLES:
        return {}
    return {"show_notifications": True, "unread_notification_count": unread_for(user).count()}
