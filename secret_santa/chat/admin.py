from django.contrib import admin
from import_export.admin import ImportExportModelAdmin

from events.admin import HidePairsMixin

from .models import ChatMessage, Corporate_DB


@admin.register(Corporate_DB)
class CorporateDBAdmin(ImportExportModelAdmin):
    list_display = ("company_name", "department_name")
    search_fields = ("company_name", "department_name")
    list_filter = ("company_name",)


@admin.register(ChatMessage)
class ChatMessageAdmin(HidePairsMixin, admin.ModelAdmin):
    # Messages are private between a Secret Santa and their giftee. Admins see only
    # that a message exists: not the text, not whose thread it is, and they can't
    # edit or add messages.
    list_display = ("id", "created_at")
    fields = ("created_at",)
    readonly_fields = ("created_at",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
