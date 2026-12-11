
from django.contrib.auth.views import (
    LogoutView,
    PasswordResetDoneView,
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

    # Password reset
    path(
        "password-reset/",
        views.ResetPasswordView.as_view(),
        name="password_reset",
    ),

    path(
        "password-reset/done/",
        PasswordResetDoneView.as_view(
            template_name="user_admin/password_reset_done.html"
        ),
        name="password_reset_done",
    ),

    path(
        "reset/<uidb64>/<token>/",
        views.ResetConfirmView.as_view(),
        name="password_reset_confirm",
    ),

    path(
        "reset/done/",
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
]
