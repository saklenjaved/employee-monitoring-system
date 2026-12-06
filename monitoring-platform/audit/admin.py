from django.contrib import admin

from .models import AuditDeletion, AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Nobody can add, change or delete audit records here."""

    list_display = ("created_at", "actor_email", "action", "organization", "target_type", "target_id")
    list_filter = ("action",)
    search_fields = ("actor_email", "action")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        # Nobody deletes audit entries from the admin site either. Removal will be a system-run purge (DEC-19).
        return False


@admin.register(AuditDeletion)
class AuditDeletionAdmin(admin.ModelAdmin):
    """The permanent record of audit deletions. Read-only."""

    list_display = ("created_at", "actor_email", "entry_count", "method")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
