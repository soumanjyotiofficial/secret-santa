from django.contrib import admin

from .models import CustomUser


@admin.register(CustomUser)
class CustomUserAdmin(admin.ModelAdmin):
    list_display = ("username", "email", "first_name", "last_name", "phone_number", "is_representative")
    list_filter = ("is_staff", "is_superuser", "is_active", "is_representative")
    search_fields = ("username", "email", "phone_number")
    exclude = ("password",)
