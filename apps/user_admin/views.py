
import os
import sqlite3
import tempfile

from pathlib import Path
from functools import wraps
from django.core.exceptions import PermissionDenied

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.contrib.auth.views import (
    LoginView,
    PasswordResetView,
    PasswordResetConfirmView,
    PasswordChangeView,
)
from django.http import HttpResponse
from django.shortcuts import (
    get_object_or_404,
    redirect,
    render,
)
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import (
    User,
    ShopProfile,
    InvoiceSettings,
    UserPreference,
    AuditLog,
    BackupLog,
)

from .forms import (
    LoginForm,
    UserCreateForm,
    UserUpdateForm,
    ShopProfileForm,
    InvoiceSettingsForm,
    PreferenceForm,
)

from .audit import log_action, Action




class UserLoginView(LoginView):

    template_name = "user_admin/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):

        response = super().form_valid(form)

        log_action(
            Action.LOGIN,
            "accounts",
            request=self.request,
            user=self.request.user,
        )

        return response

    def form_invalid(self, form):

        log_action(
            Action.LOGIN_FAILED,
            "accounts",
            request=self.request,
        )

        return super().form_invalid(form)


class ResetPasswordView(PasswordResetView):

    template_name = "user_admin/password_reset_form.html"

    email_template_name = (
        "user_admin/password_reset_email.html"
    )

    subject_template_name = (
        "user_admin/password_reset_subject.txt"
    )

    success_url = reverse_lazy(
        "user_admin:password_reset_done"
    )


class ResetConfirmView(PasswordResetConfirmView):

    template_name = "user_admin/password_reset_confirm.html"

    success_url = reverse_lazy(
        "user_admin:password_reset_complete"
    )


class ChangePasswordView(PasswordChangeView):

    template_name = "user_admin/password_change_form.html"

    success_url = reverse_lazy(
        "user_admin:dashboard"
    )

    def form_valid(self, form):

        response = super().form_valid(form)

        log_action(
            Action.PASSWORD_CHANGED,
            "accounts",
            request=self.request,
        )

        messages.success(
            self.request,
            "Password changed successfully.",
        )

        return response




def admin_required(view):
    @wraps(view)
    def _wrapped_view(request, *args, **kwargs):
        if not request.user.is_authenticated:
            raise PermissionDenied

        if not (
            request.user.is_superuser
            or request.user.role == "Admin"
        ):
            raise PermissionDenied

        return view(request, *args, **kwargs)

    return _wrapped_view






@login_required
def dashboard_view(request):

    context = {
        "current_user": request.user,
        "user_role": request.user.role or "No role assigned",
        "users_count": User.objects.count(),
        "audit_count": AuditLog.objects.count(),
    }

    return render(
        request,
        "user_admin/dashboard.html",
        context,
    )



@login_required
@admin_required
def user_list(request):

    users = User.objects.prefetch_related(
        "groups"
    ).order_by(
        "username"
    )

    return render(
        request,
        "user_admin/user_list.html",
        {"users": users},
    )


@login_required
@admin_required
def user_create(request):

    form = UserCreateForm(
        request.POST or None
    )

    if request.method == "POST" and form.is_valid():

        user = form.save()

        log_action(
            Action.CREATE,
            "users",
            request=request,
            obj=user,
        )

        messages.success(
            request,
            "User created successfully.",
        )

        return redirect("user_admin:user_list")

    return render(
        request,
        "user_admin/form.html",
        {
            "form": form,
            "title": "Add User",
        },
    )


@login_required
@admin_required
def user_edit(request, pk):

    user = get_object_or_404(
        User,
        pk=pk,
    )

    form = UserUpdateForm(
        request.POST or None,
        instance=user,
    )

    if request.method == "POST" and form.is_valid():

        updated_user = form.save()

        log_action(
            Action.UPDATE,
            "users",
            request=request,
            obj=updated_user,
        )

        messages.success(
            request,
            "User updated successfully.",
        )

        return redirect("user_admin:user_list")

    return render(
        request,
        "user_admin/form.html",
        {
            "form": form,
            "title": "Edit User",
        },
    )


@login_required
@admin_required
@require_POST
def user_toggle(request, pk):

    user = get_object_or_404(
        User,
        pk=pk,
    )

    if user.pk == request.user.pk:

        messages.error(
            request,
            "You cannot deactivate your own account.",
        )

    else:

        user.is_active = not user.is_active

        user.save(
            update_fields=["is_active"]
        )

        action = (
            Action.ACTIVATE
            if user.is_active
            else Action.DEACTIVATE
        )

        log_action(
            action,
            "users",
            request=request,
            obj=user,
        )

        messages.success(
            request,
            "User status updated successfully.",
        )

    return redirect("user_admin:user_list")




@login_required
def profile(request):

    return render(
        request,
        "user_admin/profile.html",
        {
            "profile_user": request.user,
        },
    )



@login_required
@admin_required
def shop_settings(request):

    shop = ShopProfile.objects.first()

    if shop is None:
        shop = ShopProfile.objects.create()

    invoice_settings, _ = InvoiceSettings.objects.get_or_create(
        shop=shop
    )

    shop_form = ShopProfileForm(
        request.POST or None,
        request.FILES or None,
        instance=shop,
    )

    invoice_form = InvoiceSettingsForm(
        request.POST or None,
        instance=invoice_settings,
    )

    if (
        request.method == "POST"
        and shop_form.is_valid()
        and invoice_form.is_valid()
    ):

        shop_form.save()
        invoice_form.save()

        log_action(
            Action.SETTINGS_UPDATED,
            "shop",
            request=request,
            obj=shop,
        )

        messages.success(
            request,
            "Shop and invoice settings saved successfully.",
        )

        return redirect("user_admin:shop_settings")

    return render(
        request,
        "user_admin/shop_settings.html",
        {
            "shop_form": shop_form,
            "invoice_form": invoice_form,
        },
    )




@login_required
def preferences(request):

    preference, _ = UserPreference.objects.get_or_create(
        user=request.user
    )

    form = PreferenceForm(
        request.POST or None,
        instance=preference,
    )

    if request.method == "POST" and form.is_valid():

        form.save()

        messages.success(
            request,
            "Preferences saved successfully.",
        )

        return redirect("user_admin:preferences")

    return render(
        request,
        "user_admin/form.html",
        {
            "form": form,
            "title": "Language & Theme",
        },
    )



@login_required
@admin_required
def audit_log(request):

    logs = AuditLog.objects.select_related(
        "user"
    )[:300]

    return render(
        request,
        "user_admin/audit_log.html",
        {
            "logs": logs,
        },
    )



@login_required
@admin_required
def backup_download(request):

    database = settings.DATABASES["default"]

    if database["ENGINE"] != "django.db.backends.sqlite3":

        messages.error(
            request,
            "This backup endpoint currently supports SQLite only. "
            "Configure a database-specific backup process for MySQL.",
        )

        return redirect("user_admin:dashboard")

    source_path = Path(database["NAME"])

    if not source_path.is_file():

        messages.error(
            request,
            "Database file not found.",
        )

        return redirect("user_admin:dashboard")

    filename = (
        f"billing_backup_{timezone.now():%Y%m%d_%H%M%S}.sqlite3"
    )

    temp_path = None

    try:

        with tempfile.NamedTemporaryFile(
            suffix=".sqlite3",
            delete=False,
        ) as temp_file:

            temp_path = temp_file.name

        with sqlite3.connect(source_path) as source_db:

            with sqlite3.connect(temp_path) as backup_db:

                source_db.backup(backup_db)

        backup_content = Path(temp_path).read_bytes()

        backup_log = BackupLog.objects.create(
            created_by=request.user,
            filename=filename,
            status=BackupLog.Status.SUCCESS,
            message="SQLite backup downloaded successfully.",
        )

        log_action(
            Action.BACKUP,
            "backup",
            request=request,
            obj=backup_log,
        )

        response = HttpResponse(
            backup_content,
            content_type="application/vnd.sqlite3",
        )

        response["Content-Disposition"] = (
            f'attachment; filename="{filename}"'
        )

        return response

    except Exception:

        BackupLog.objects.create(
            created_by=request.user,
            filename=filename,
            status=BackupLog.Status.FAILED,
            message="Database backup failed.",
        )

        messages.error(
            request,
            "Unable to create database backup.",
        )

        return redirect("user_admin:dashboard")

    finally:

        if temp_path and os.path.exists(temp_path):
            os.remove(temp_path)


@login_required
def dashboard_view(request):

    context = {
        "current_user": request.user,
        "user_role": request.user.role or "No role assigned",
        "users_count": User.objects.count(),
        "audit_count": AuditLog.objects.count(),
        "shop_profile": ShopProfile.objects.first(),
    }

    return render(
        request,
        "user_admin/dashboard.html",
        context,
    )
