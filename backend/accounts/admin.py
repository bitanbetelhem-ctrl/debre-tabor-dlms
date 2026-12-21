from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import AuditLog, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ("username", "email", "full_name", "role", "phone", "driving_school", "is_active")
    list_filter = ("role", "is_active", "driving_school")
    search_fields = ("username", "email", "first_name", "last_name", "phone", "national_id")
    fieldsets = BaseUserAdmin.fieldsets + (
        (
            "Transport Office Profile",
            {
                "fields": (
                    "role",
                    "phone",
                    "national_id",
                    "date_of_birth",
                    "gender",
                    "address",
                    "kebele",
                    "education_level",
                    "photo",
                    "driving_school",
                    "license_badge_number",
                )
            },
        ),
    )


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "actor", "actor_role", "action", "resource_type", "resource_id")
    list_filter = ("actor_role", "action")
    search_fields = ("description", "actor__username", "resource_type", "resource_id")
    readonly_fields = [f.name for f in AuditLog._meta.fields]
