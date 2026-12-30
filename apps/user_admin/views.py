import os
import re
import shutil
import sqlite3
import subprocess
import tempfile
import uuid
import secrets

from pathlib import Path
from functools import wraps
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.hashers import make_password, check_password
from django.contrib.auth.views import LoginView, PasswordChangeView
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone, translation
from django.views.decorators.http import require_POST

from .models import (
    User,
    ShopProfile,
    InvoiceSettings,
    UserPreference,
    AuditLog,
    BackupLog,
    PasswordResetOTP,
)

from .forms import (
    LoginForm,
    UserCreateForm,
    UserUpdateForm,
    ShopProfileForm,
    InvoiceSettingsForm,
    PreferenceForm,
    PasswordResetRequestForm,
    OTPVerificationForm,
    NewPasswordForm,
)

from .audit import log_action, Action



# LOGIN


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



# PASSWORD RESET REQUEST


def password_reset_request(request):
    """Start password reset without revealing account existence."""

    if request.method == "POST":

        form = PasswordResetRequestForm(request.POST)

        if form.is_valid():

            email = form.cleaned_data["email"].strip().lower()

            user = User.objects.filter(
                email__iexact=email,
                is_active=True,
            ).first()

            request.session["password_reset_otp_id"] = "invalid"

            if user:

                now = timezone.now()

                recent_requests = PasswordResetOTP.objects.filter(
                    user=user,
                    created_at__gte=now - timedelta(hours=1),
                ).count()

                last_request = PasswordResetOTP.objects.filter(
                    user=user,
                ).order_by("-created_at").first()

                cooldown_passed = not (
                    last_request
                    and last_request.created_at
                    > now - timedelta(seconds=60)
                )

                if recent_requests < 5 and cooldown_passed:

                    otp = str(
                        secrets.randbelow(900000) + 100000
                    )

                    challenge = PasswordResetOTP.objects.create(
                        user=user,
                        otp_hash=make_password(otp),
                        expires_at=now + timedelta(minutes=10),
                    )

                    try:

                        sent_count = send_mail(
                            subject="Billing Software Password Reset OTP",
                            message=(
                                f"Your password reset OTP is {otp}.\n"
                                "This OTP expires in 10 minutes.\n"
                                "Do not share this OTP with anyone."
                            ),
                            from_email=None,
                            recipient_list=[user.email],
                            fail_silently=False,
                        )

                    except Exception:
                        sent_count = 0

                    if sent_count == 1:

                        PasswordResetOTP.objects.filter(
                            user=user,
                            is_used=False,
                        ).exclude(
                            pk=challenge.pk
                        ).update(
                            is_used=True
                        )

                        request.session[
                            "password_reset_otp_id"
                        ] = challenge.pk

                    else:

                        challenge.is_used = True

                        challenge.save(
                            update_fields=["is_used"]
                        )

            return redirect(
                "user_admin:password_reset_otp"
            )

    else:

        form = PasswordResetRequestForm()

    return render(
        request,
        "user_admin/password_reset_form.html",
        {"form": form},
    )



# OTP VERIFICATION


def password_reset_otp(request):
    """Verify OTP and store verified state in session."""

    challenge_id = request.session.get(
        "password_reset_otp_id"
    )

    if not challenge_id:

        return redirect(
            "user_admin:password_reset"
        )

    if challenge_id == "invalid":

        form = OTPVerificationForm(
            request.POST or None
        )

        if request.method == "POST" and form.is_valid():

            form.add_error(
                "otp",
                "The OTP could not be verified. "
                "Request a new password reset code.",
            )

        return render(
            request,
            "user_admin/password_reset_otp.html",
            {"form": form},
        )

    if request.method == "POST":

        form = OTPVerificationForm(request.POST)

    else:

        form = OTPVerificationForm()

    if request.method == "POST" and form.is_valid():

        otp_valid = False
        retry_allowed = False

        with transaction.atomic():

            challenge = (
                PasswordResetOTP.objects
                .select_for_update()
                .select_related("user")
                .filter(
                    pk=challenge_id,
                    is_used=False,
                )
                .first()
            )

            if (
                challenge is None
                or challenge.is_expired()
                or not challenge.user.is_active
            ):

                retry_allowed = False

            elif challenge.attempts >= 5:

                challenge.is_used = True

                challenge.save(
                    update_fields=["is_used"]
                )

                retry_allowed = False

            else:

                challenge.attempts += 1

                challenge.save(
                    update_fields=["attempts"]
                )

                otp_valid = check_password(
                    form.cleaned_data["otp"],
                    challenge.otp_hash,
                )

                if otp_valid:

                    retry_allowed = False

                elif challenge.attempts < 5:

                    retry_allowed = True

                else:

                    challenge.is_used = True

                    challenge.save(
                        update_fields=["is_used"]
                    )

                    retry_allowed = False

        if otp_valid:

            request.session.cycle_key()

            request.session.pop(
                "password_reset_otp_id",
                None,
            )

            request.session[
                "password_reset_verified_id"
            ] = challenge.pk

            return redirect(
                "user_admin:password_reset_new"
            )

        if not retry_allowed:

            request.session.pop(
                "password_reset_otp_id",
                None,
            )

        form.add_error(
            "otp",
            (
                "Incorrect OTP. Try again."
                if retry_allowed
                else
                "Invalid or expired OTP. "
                "Request a new password reset code."
            ),
        )

    return render(
        request,
        "user_admin/password_reset_otp.html",
        {"form": form},
    )



# NEW PASSWORD


def password_reset_new(request):
    """Change password only after successful OTP verification."""

    challenge_id = request.session.get(
        "password_reset_verified_id"
    )

    if not challenge_id:

        return redirect(
            "user_admin:password_reset"
        )

    challenge = (
        PasswordResetOTP.objects
        .select_related("user")
        .filter(
            pk=challenge_id,
            is_used=False,
        )
        .first()
    )

    if (
        challenge is None
        or challenge.is_expired()
        or not challenge.user.is_active
    ):

        request.session.pop(
            "password_reset_verified_id",
            None,
        )

        return redirect(
            "user_admin:password_reset"
        )

    if request.method == "POST":

        form = NewPasswordForm(
            challenge.user,
            request.POST,
        )

        if form.is_valid():

            with transaction.atomic():

                locked_challenge = (
                    PasswordResetOTP.objects
                    .select_for_update()
                    .select_related("user")
                    .filter(
                        pk=challenge_id,
                        is_used=False,
                    )
                    .first()
                )

                if (
                    locked_challenge is None
                    or locked_challenge.is_expired()
                    or not locked_challenge.user.is_active
                ):

                    locked_challenge = None

                else:

                    form.save()

                    locked_challenge.is_used = True

                    locked_challenge.save(
                        update_fields=["is_used"]
                    )

            if locked_challenge is None:

                request.session.pop(
                    "password_reset_verified_id",
                    None,
                )

                return redirect(
                    "user_admin:password_reset"
                )

            request.session.pop(
                "password_reset_otp_id",
                None,
            )

            request.session.pop(
                "password_reset_verified_id",
                None,
            )

            request.session.cycle_key()

            return redirect(
                "user_admin:password_reset_complete"
            )

    else:

        form = NewPasswordForm(challenge.user)

    return render(
        request,
        "user_admin/password_reset_new.html",
        {"form": form},
    )



# CHANGE PASSWORD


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



# ROLE CHECK


def user_has_role(user, role_name):

    if not user.is_authenticated:
        return False

    if user.is_superuser:
        return True

    return user.groups.filter(
        name=role_name
    ).exists()


def admin_required(view):

    @wraps(view)
    def _wrapped_view(request, *args, **kwargs):

        if not request.user.is_authenticated:
            raise PermissionDenied

        if not user_has_role(request.user, "Admin"):
            raise PermissionDenied

        return view(request, *args, **kwargs)

    return _wrapped_view



# DASHBOARD


@login_required
def dashboard_view(request):

    user_role = (
        request.user.groups.filter(
            name__in=[
                "Admin",
                "Accountant",
                "Cashier",
            ]
        )
        .values_list(
            "name",
            flat=True,
        )
        .first()
    )

    context = {
        "current_user": request.user,
        "user_role": user_role or "No role assigned",
        "users_count": User.objects.count(),
        "audit_count": AuditLog.objects.count(),
        "shop_profile": ShopProfile.objects.first(),
    }

    return render(
        request,
        "user_admin/dashboard.html",
        context,
    )



# USER LIST - SEARCH AND FILTER


@login_required
@admin_required
def user_list(request):

    users = User.objects.prefetch_related(
        "groups"
    ).order_by(
        "-date_joined"
    )

    search = request.GET.get(
        "search",
        "",
    ).strip()

    role = request.GET.get(
        "role",
        "",
    ).strip()

    status = request.GET.get(
        "status",
        "",
    ).strip()

    # Search by username, first name, last name, email and phone
    if search:

        users = users.filter(
            Q(username__icontains=search)
            | Q(first_name__icontains=search)
            | Q(last_name__icontains=search)
            | Q(email__icontains=search)
            | Q(phone__icontains=search)
        )

    # Filter by Django Groups
    allowed_roles = [
        "Admin",
        "Accountant",
        "Cashier",
    ]

    if role in allowed_roles:

        users = users.filter(
            groups__name=role
        )

    # Filter by account status
    if status == "active":

        users = users.filter(
            is_active=True
        )

    elif status == "inactive":

        users = users.filter(
            is_active=False
        )

    users = users.distinct()

    context = {
        "users": users,
        "search": search,
        "selected_role": role,
        "selected_status": status,
    }

    return render(
        request,
        "user_admin/user_list.html",
        context,
    )



# USER CREATE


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

        return redirect(
            "user_admin:user_list"
        )

    return render(
        request,
        "user_admin/form.html",
        {
            "form": form,
            "title": "Add User",
        },
    )



# USER EDIT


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

        return redirect(
            "user_admin:user_list"
        )

    return render(
        request,
        "user_admin/form.html",
        {
            "form": form,
            "title": "Edit User",
        },
    )



# USER DETAILS


@login_required
@admin_required
def user_detail(request, pk):

    selected_user = get_object_or_404(
        User.objects.prefetch_related("groups"),
        pk=pk,
    )

    return render(
        request,
        "user_admin/user_detail.html",
        {
            "selected_user": selected_user,
        },
    )



# ACTIVATE / DEACTIVATE USER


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

    return redirect(
        "user_admin:user_list"
    )



# USER PROFILE


@login_required
def profile(request):

    return render(
        request,
        "user_admin/profile.html",
        {
            "profile_user": request.user,
        },
    )



# SHOP SETTINGS


@login_required
@admin_required
def shop_settings(request):

    shop = ShopProfile.objects.first()

    if shop is None:

        shop = ShopProfile.objects.create()

    invoice_settings, _ = (
        InvoiceSettings.objects.get_or_create(
            shop=shop
        )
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

        return redirect(
            "user_admin:shop_settings"
        )

    return render(
        request,
        "user_admin/shop_settings.html",
        {
            "shop_form": shop_form,
            "invoice_form": invoice_form,
        },
    )



# LANGUAGE AND THEME PREFERENCES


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

        preference = form.save()

        translation.activate(
            preference.language
        )

        request.session[
            translation.LANGUAGE_SESSION_KEY
        ] = preference.language

        messages.success(
            request,
            "Preferences saved successfully.",
        )

        return redirect(
            "user_admin:preferences"
        )

    return render(
        request,
        "user_admin/form.html",
        {
            "form": form,
            "title": "Language & Theme",
        },
    )



# AUDIT LOG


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



# MYSQL BACKUP HELPERS


def _mysql_executable(name):

    found = shutil.which(name)

    if found:
        return found

    candidate = (
        Path(
            r"C:\Program Files\MySQL\MySQL Server 8.4\bin"
        )
        / f"{name}.exe"
    )

    if candidate.is_file():
        return str(candidate)

    raise FileNotFoundError(
        f"{name}.exe was not found."
    )


def _mysql_option_value(value):

    return (
        str(value)
        .replace("\\", "\\\\")
        .replace('"', '\\"')
    )


def _mysql_option_file(database, folder):

    option_path = (
        Path(folder) / "mysql-client.cnf"
    )

    values = {
        "host": database.get("HOST") or "localhost",
        "user": database.get("USER") or "",
        "password": database.get("PASSWORD") or "",
        "port": database.get("PORT") or "3306",
        "protocol": "TCP",
        "default-character-set": "utf8mb4",
    }

    with option_path.open(
        "w",
        encoding="utf-8",
        newline="\n",
    ) as handle:

        handle.write("[client]\n")

        for key, value in values.items():

            handle.write(
                f'{key}="{_mysql_option_value(value)}"\n'
            )

    return option_path


def _mysql_dump_bytes(database):

    if not database.get("NAME") or not database.get("USER"):

        raise ValueError(
            "MySQL database configuration is incomplete."
        )

    with tempfile.TemporaryDirectory(
        prefix="billing_mysql_backup_"
    ) as folder:

        option_file = _mysql_option_file(
            database,
            folder,
        )

        command = [
            _mysql_executable("mysqldump"),
            f"--defaults-extra-file={option_file}",
            "--single-transaction",
            "--quick",
            "--routines",
            "--triggers",
            "--events",
            "--no-tablespaces",
            "--column-statistics=0",
            "--skip-lock-tables",
            str(database["NAME"]),
        ]

        result = subprocess.run(
            command,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=300,
            check=False,
        )

        if result.returncode != 0:

            error = result.stderr.decode(
                "utf-8",
                errors="replace",
            )

            raise RuntimeError(
                f"MySQL backup failed: {error[:1500]}"
            )

        if not result.stdout:

            raise RuntimeError(
                "MySQL backup returned an empty file."
            )

        return result.stdout



# DATABASE BACKUP


def _database_backup_bytes(database):

    engine = database.get("ENGINE", "")

    if engine == "django.db.backends.mysql":

        return (
            _mysql_dump_bytes(database),
            "sql",
            "application/sql",
        )

    if engine == "django.db.backends.sqlite3":

        source_path = Path(
            database["NAME"]
        )

        if not source_path.is_file():

            raise FileNotFoundError(
                "SQLite database file was not found."
            )

        temp_path = None
        source_db = None
        backup_db = None

        try:

            with tempfile.NamedTemporaryFile(
                suffix=".sqlite3",
                delete=False,
            ) as temp_file:

                temp_path = temp_file.name

            source_db = sqlite3.connect(
                source_path
            )

            backup_db = sqlite3.connect(
                temp_path
            )

            source_db.backup(
                backup_db
            )

            backup_db.close()
            backup_db = None

            source_db.close()
            source_db = None

            return (
                Path(temp_path).read_bytes(),
                "sqlite3",
                "application/vnd.sqlite3",
            )

        finally:

            if backup_db is not None:
                backup_db.close()

            if source_db is not None:
                source_db.close()

            if temp_path and os.path.exists(temp_path):
                os.remove(temp_path)

    raise ValueError(
        "The configured database engine is not supported."
    )



# BACKUP LOG


def _save_backup_log(
    request,
    filename,
    status,
    message,
):

    backup_log = BackupLog.objects.create(
        created_by=request.user,
        filename=filename,
        status=status,
        message=message,
    )

    return backup_log



# BACKUP DOWNLOAD


@login_required
@admin_required
def backup_download(request):

    database = settings.DATABASES["default"]

    extension = (
        "sql"
        if database.get("ENGINE")
        == "django.db.backends.mysql"
        else "sqlite3"
    )

    filename = (
        f"billing_backup_"
        f"{timezone.now():%Y%m%d_%H%M%S}."
        f"{extension}"
    )

    try:

        backup_content, extension, content_type = (
            _database_backup_bytes(database)
        )

        backup_log = _save_backup_log(
            request,
            filename,
            BackupLog.Status.SUCCESS,
            (
                f"{extension.upper()} database "
                "backup downloaded successfully."
            ),
        )

        log_action(
            Action.BACKUP,
            "backup",
            request=request,
            obj=backup_log,
            details={
                "filename": filename,
            },
        )

        response = HttpResponse(
            backup_content,
            content_type=content_type,
        )

        response["Content-Disposition"] = (
            f'attachment; filename="{filename}"'
        )

        response["X-Content-Type-Options"] = "nosniff"

        return response

    except Exception as exc:

        try:

            backup_log = _save_backup_log(
                request,
                filename,
                BackupLog.Status.FAILED,
                (
                    "Database backup failed: "
                    f"{str(exc)[:1000]}"
                ),
            )

            log_action(
                Action.BACKUP,
                "backup",
                request=request,
                obj=backup_log,
                details={
                    "filename": filename,
                    "status": "FAILED",
                },
            )

        except Exception:
            pass

        messages.error(
            request,
            "Unable to create database backup. "
            "Check the server log.",
        )

        return redirect(
            "user_admin:dashboard"
        )



# VALIDATE MYSQL DUMP


def _validate_mysql_dump(sql_path):

    content = sql_path.read_text(
        encoding="utf-8",
        errors="replace",
    )

    if "-- MySQL dump" not in content[:8192]:

        raise ValueError(
            "Invalid MySQL dump file."
        )

    forbidden_patterns = [
        r"(?im)^\s*USE\s+",
        r"(?im)^\s*CREATE\s+(DATABASE|SCHEMA)\b",
        r"(?im)^\s*DROP\s+(DATABASE|SCHEMA)\b",
        r"(?im)^\s*GRANT\b",
        r"(?im)^\s*REVOKE\b",
        r"(?im)^\s*(CREATE|ALTER|DROP)\s+USER\b",
        r"(?im)^\s*SET\s+GLOBAL\b",
        r"(?im)^\s*(INSTALL|UNINSTALL)\s+PLUGIN\b",
        r"(?im)^\s*SHUTDOWN\b",
    ]

    for pattern in forbidden_patterns:

        if re.search(pattern, content):

            raise ValueError(
                "Backup contains a prohibited SQL statement."
            )

    return True



# DATABASE RESTORE


@login_required
@admin_required
def restore_database(request):

    if request.method == "GET":

        return render(
            request,
            "user_admin/backup_restore.html",
        )

    if request.method != "POST":

        return redirect(
            "user_admin:backup_restore"
        )

    database = settings.DATABASES["default"]

    # Restore is disabled unless explicitly enabled.
    if (
        os.environ.get(
            "BILLING_ALLOW_DATABASE_RESTORE"
        ) != "1"
    ):

        messages.error(
            request,
            "Database restore is disabled. "
            "Enable it explicitly before restoring.",
        )

        return redirect(
            "user_admin:backup_restore"
        )

    if database.get("ENGINE") != "django.db.backends.mysql":

        messages.error(
            request,
            "MySQL restore is supported only.",
        )

        return redirect(
            "user_admin:backup_restore"
        )

    if request.POST.get("confirmation") != "RESTORE":

        messages.error(
            request,
            "Type RESTORE to confirm.",
        )

        return redirect(
            "user_admin:backup_restore"
        )

    uploaded_file = request.FILES.get(
        "backup_file"
    )

    if not uploaded_file:

        messages.error(
            request,
            "Select a backup file.",
        )

        return redirect(
            "user_admin:backup_restore"
        )

    if not uploaded_file.name.lower().endswith(".sql"):

        messages.error(
            request,
            "Only SQL backup files are accepted.",
        )

        return redirect(
            "user_admin:backup_restore"
        )

    max_size = 100 * 1024 * 1024

    if (
        uploaded_file.size <= 0
        or uploaded_file.size > max_size
    ):

        messages.error(
            request,
            "Backup file must be between 1 byte and 100 MB.",
        )

        return redirect(
            "user_admin:backup_restore"
        )

    uploaded_path = None
    safety_path = None

    try:

        # Keep safety backup outside public folders.
        safety_directory = (
            Path(settings.BASE_DIR)
            / "private_backups"
        )

        safety_directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        stamp = timezone.now().strftime(
            "%Y%m%d_%H%M%S"
        )

        unique_id = uuid.uuid4().hex[:8]

        safety_path = (
            safety_directory
            / f"pre_restore_{stamp}_{unique_id}.sql"
        )

        # Take a safety backup before restore.
        safety_content = _mysql_dump_bytes(
            database
        )

        if not safety_content:

            raise RuntimeError(
                "Safety backup generation failed."
            )

        safety_path.write_bytes(
            safety_content
        )

        # Save uploaded SQL file temporarily.
        with tempfile.NamedTemporaryFile(
            suffix=".sql",
            delete=False,
        ) as temp_file:

            uploaded_path = Path(
                temp_file.name
            )

            for chunk in uploaded_file.chunks():

                temp_file.write(chunk)

        # Validate uploaded SQL file.
        _validate_mysql_dump(
            uploaded_path
        )

        with tempfile.TemporaryDirectory(
            prefix="billing_mysql_restore_"
        ) as folder:

            option_file = _mysql_option_file(
                database,
                folder,
            )

            command = [
                _mysql_executable("mysql"),
                f"--defaults-extra-file={option_file}",
                "--database",
                str(database["NAME"]),
                "--default-character-set=utf8mb4",
            ]

            with uploaded_path.open("rb") as sql_file:

                result = subprocess.run(
                    command,
                    stdin=sql_file,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=600,
                    check=False,
                )

            if result.returncode != 0:

                error = result.stderr.decode(
                    "utf-8",
                    errors="replace",
                )

                raise RuntimeError(
                    f"MySQL restore failed: {error[:1500]}"
                )

        backup_log = _save_backup_log(
            request,
            uploaded_file.name[:255],
            BackupLog.Status.SUCCESS,
            (
                "Restore completed. "
                f"Safety backup: {safety_path}"
            ),
        )

        log_action(
            Action.RESTORE,
            "backup",
            request=request,
            obj=backup_log,
            details={
                "uploaded_file": uploaded_file.name[:255],
                "safety_backup": str(safety_path),
            },
        )

        messages.success(
            request,
            "Restore command completed. "
            "Verify application data.",
        )

    except Exception as exc:

        try:

            backup_log = _save_backup_log(
                request,
                uploaded_file.name[:255],
                BackupLog.Status.FAILED,
                (
                    "Restore failed: "
                    f"{str(exc)[:1000]}"
                ),
            )

            log_action(
                Action.RESTORE,
                "backup",
                request=request,
                obj=backup_log,
                details={
                    "status": "FAILED",
                    "safety_backup": (
                        str(safety_path)
                        if safety_path
                        else ""
                    ),
                },
            )

        except Exception:
            pass

        messages.error(
            request,
            "Restore failed. Check the audit log "
            "and safety backup.",
        )

    finally:

        if uploaded_path and uploaded_path.exists():

            uploaded_path.unlink()

    return redirect(
        "user_admin:backup_restore"
    )