from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import User, UserPreference

# Register your models here.
@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = ("username", "email", "phone", "is_active")
    fieldsets = UserAdmin.fieldsets + (("Contact", {"fields": ("phone",)}),)
    add_fieldsets = UserAdmin.add_fieldsets + (("Contact", {"fields": ("email", "phone")}),)

    admin.site.register(UserPreference)