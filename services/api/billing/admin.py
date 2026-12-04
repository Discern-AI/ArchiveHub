from django.contrib import admin

from .models import LedgerEntry


@admin.register(LedgerEntry)
class LedgerEntryAdmin(admin.ModelAdmin):
    """Read-only: corrections are new entries (python manage.py grant_credits)."""

    list_display = ("created_at", "user", "kind", "credits", "reason")
    list_filter = ("kind",)
    search_fields = ("user__email", "reason", "reference")

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
