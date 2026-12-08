from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import RolePolicy, User, UserPreference


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "email", "phone", "is_active")
    fieldsets = UserAdmin.fieldsets + (("Contact", {"fields": ("phone",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Contact", {"fields": ("email", "phone")}),
    )


@admin.register(UserPreference)
class UserPreferenceAdmin(admin.ModelAdmin):
    list_display = ("user", "language", "theme")
    list_select_related = ("user",)


@admin.register(RolePolicy)
class RolePolicyAdmin(admin.ModelAdmin):
    list_display = ("group", "max_discount_percent")
    list_select_related = ("group",)