from django.conf import settings
from django.db import models
from django.db.models import Q


class Notification(models.Model):
    """One message for one person, shown in the app and also sent by email.

    The text names people and PCs only. It never holds monitoring content such as window titles or screenshots.
    """

    organization = models.ForeignKey("organizations.Organization", on_delete=models.CASCADE, related_name="+")
    recipient = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    message = models.CharField(max_length=300)
    path = models.CharField(max_length=200)  # the page in this product to open
    # Stops the same event being sent twice, for example when an agent asks to connect again.
    dedupe_key = models.CharField(max_length=100, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at", "-pk"]
        indexes = [models.Index(fields=["recipient", "read_at"])]
        constraints = [
            models.UniqueConstraint(
                fields=["recipient", "dedupe_key"], condition=~Q(dedupe_key=""), name="unique_notification_per_event"
            )
        ]
