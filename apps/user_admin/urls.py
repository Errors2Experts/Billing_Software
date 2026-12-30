
from django.contrib.auth.views import (
    LogoutView,
    PasswordResetCompleteView,
)
from django.urls import path

from . import views


app_name = "user_admin"


urlpatterns = [
    # Authentication
    path(
        "login/",
        views.UserLoginView.as_view(),
        name="login",
    ),
    path(
        "logout/",
        LogoutView.as_view(),
        name="logout",
    ),

    # Dashboard
    path(
        "dashboard/",
        views.dashboard_view,
        name="dashboard",
    ),

    # Password reset using email OTP
    path(
        "password-reset/",
        views.password_reset_request,
        name="password_reset",
    ),
    path(
        "password-reset/otp/",
        views.password_reset_otp,
        name="password_reset_otp",
    ),
    path(
        "password-reset/new-password/",
        views.password_reset_new,
        name="password_reset_new",
    ),
    path(
        "password-reset/complete/",
        PasswordResetCompleteView.as_view(
            template_name="user_admin/password_reset_complete.html"
        ),
        name="password_reset_complete",
    ),

    # Password change
    path(
        "password-change/",
        views.ChangePasswordView.as_view(),
        name="password_change",
    ),

    # User management
    path(
        "users/",
        views.user_list,
        name="user_list",
    ),
    path(
        "users/add/",
        views.user_create,
        name="user_create",
    ),


path(
    "users/<int:pk>/",
    views.user_detail,
    name="user_detail",
),

    path(
        "users/<int:pk>/edit/",
        views.user_edit,
        name="user_edit",
    ),
    path(
        "users/<int:pk>/toggle/",
        views.user_toggle,
        name="user_toggle",
    ),

    # Profile and settings
    path(
        "profile/",
        views.profile,
        name="profile",
    ),
    path(
        "shop-settings/",
        views.shop_settings,
        name="shop_settings",
    ),
    path(
        "preferences/",
        views.preferences,
        name="preferences",
    ),

    # Audit and backup
    path(
        "audit-log/",
        views.audit_log,
        name="audit_log",
    ),
    path(
        "backup/",
        views.backup_download,
        name="backup",
    ),
    path(
        "backup/restore/",
        views.restore_database,
        name="backup_restore",
    ),
]
