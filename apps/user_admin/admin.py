
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import (
    User,
    UserPreference,
    RolePolicy,
    ShopProfile,
    InvoiceSettings,
    AuditLog,
    BackupLog,
)


@admin.register(User)
class UserAdmin(BaseUserAdmin):

    list_display = (
        "username",
        "email",
        "phone",
        "is_active",
        "is_staff",
    )

    list_filter = (
        "is_active",
        "is_staff",
        "groups",
    )

    search_fields = (
        "username",
        "email",
        "phone",
    )

    fieldsets = BaseUserAdmin.fieldsets + (
        (
            "Contact & Security",
            {
                "fields": (
                    "phone",
                    "failed_login_attempts",
                    "locked_until",
                )
            },
        ),
    )


admin.site.register([
    UserPreference,
    RolePolicy,
    ShopProfile,
    InvoiceSettings,
    AuditLog,
    BackupLog,
])
