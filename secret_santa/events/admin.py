from django import forms
from django.contrib import admin

from .models import AffiliateSettings, Event, EventMember

PRIVATE_LOOKUPS = ("giftee", "secret_santa", "santa_messages", "santa", "from_santa")


class HidePairsMixin:
    """Block admin URL filters such as ?giftee__id__exact=5, which would reveal
    who is whose Secret Santa."""

    def lookup_allowed(self, lookup, value, request=None):
        if any(part in PRIVATE_LOOKUPS for part in lookup.split("__")):
            return False
        return super().lookup_allowed(lookup, value, request)


@admin.register(AffiliateSettings)
class AffiliateSettingsAdmin(admin.ModelAdmin):
    """One row of settings: add it once, then edit it."""
    list_display = ("__str__", "enabled", "store_domain", "affiliate_tag")

    def has_add_permission(self, request):
        return not AffiliateSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


class EventMemberInline(admin.TabularInline):
    model = EventMember
    extra = 0
    fields = ("user", "has_revealed")
    readonly_fields = ("has_revealed",)
    raw_id_fields = ("user",)


@admin.register(Event)
class EventAdmin(HidePairsMixin, admin.ModelAdmin):
    list_display = ("company_name", "code", "department", "title", "representative", "drawn_at")
    list_filter = ("company_name",)
    search_fields = ("company_name", "code", "department", "title")
    readonly_fields = ("code",)
    inlines = [EventMemberInline]


class EventMemberAddForm(forms.ModelForm):
    class Meta:
        model = EventMember
        fields = ("event", "user", "wishlist")

    def clean_event(self):
        event = self.cleaned_data["event"]
        if event.is_drawn:
            raise forms.ValidationError(
                "Secret Santas are already assigned for this organization. Reset the assignment "
                "on the organization page first, then add the member and assign again."
            )
        return event


@admin.register(EventMember)
class EventMemberAdmin(HidePairsMixin, admin.ModelAdmin):
    list_display = ("user", "event", "has_revealed")
    list_filter = ("event__company_name",)
    # Who-gifts-whom stays hidden from admins too: there is no giftee field anywhere.
    # New members can be added (organization, person, wishlist), but an existing
    # member can't be edited, which would otherwise let someone swap assignments.
    exclude = ("giftee",)
    autocomplete_fields = ("event", "user")
    VIEW_FIELDS = ("event", "user", "wishlist", "has_revealed", "joined_at")

    def get_form(self, request, obj=None, **kwargs):
        if obj is None:
            kwargs["form"] = EventMemberAddForm
        return super().get_form(request, obj, **kwargs)

    def get_fields(self, request, obj=None):
        return ("event", "user", "wishlist") if obj is None else self.VIEW_FIELDS

    def get_readonly_fields(self, request, obj=None):
        return () if obj is None else self.VIEW_FIELDS

    def has_change_permission(self, request, obj=None):
        return False
