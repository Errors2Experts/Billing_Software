
import os
import subprocess
from decimal import Decimal

from django.contrib.auth.models import AnonymousUser, Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from datetime import timedelta
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings


import sqlite3
import tempfile

from pathlib import Path
from unittest.mock import patch

from django.http import HttpResponse
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.utils import timezone
from django.views import View



from .models import (
    BackupLog,
    RolePolicy,
    User,
    UserPreference,
)
from .permissions import (
    RoleRequiredMixin,
    role_required,
)
from .roles import Role


def make_user(username, role=None):

    user = User.objects.create_user(
        username=username,
        email=f"{username}@shop.com",
        password="Pass@1234",
    )

    if role:

        group, _ = Group.objects.get_or_create(name=role)
        user.groups.add(group)

    return user


class UserModelTests(TestCase):

    def test_str_prefers_full_name_then_username(self):

        user = User(
            username="meena",
            first_name="Meena",
            last_name="K",
        )

        self.assertEqual(str(user), "Meena K")

        user.first_name = ""
        user.last_name = ""

        self.assertEqual(str(user), "meena")

    def test_blank_phone_is_stored_as_null(self):

        first = User.objects.create_user(
            "u1",
            "u1@shop.com",
            "Pass@1234",
            phone="",
        )

        second = User.objects.create_user(
            "u2",
            "u2@shop.com",
            "Pass@1234",
            phone="",
        )

        self.assertIsNone(first.phone)
        self.assertIsNone(second.phone)

    def test_email_must_be_unique(self):

        User.objects.create_user(
            "u1",
            "same@shop.com",
            "Pass@1234",
        )

        with self.assertRaises(IntegrityError), transaction.atomic():

            User.objects.create_user(
                "u2",
                "same@shop.com",
                "Pass@1234",
            )

    def test_phone_must_be_unique(self):

        User.objects.create_user(
            "u1",
            "u1@shop.com",
            "Pass@1234",
            phone="9876543210",
        )

        with self.assertRaises(IntegrityError), transaction.atomic():

            User.objects.create_user(
                "u2",
                "u2@shop.com",
                "Pass@1234",
                phone="9876543210",
            )


class UserPreferenceTests(TestCase):

    def test_new_user_gets_default_preference(self):

        user = User.objects.create_user(
            "u1",
            "u1@shop.com",
            "Pass@1234",
        )

        self.assertEqual(
            user.preference.language,
            UserPreference.Language.ENGLISH,
        )

        self.assertEqual(
            user.preference.theme,
            UserPreference.Theme.LIGHT,
        )

    def test_existing_user_does_not_get_duplicate_preference(self):

        user = User.objects.create_user(
            "u1",
            "u1@shop.com",
            "Pass@1234",
        )

        user.first_name = "Meena"
        user.save()

        self.assertEqual(
            UserPreference.objects.filter(user=user).count(),
            1,
        )

    def test_language_values(self):

        self.assertEqual(
            UserPreference.Language.values,
            ["en", "ta"],
        )


class UserAdminTests(TestCase):

    def setUp(self):

        admin_user = User.objects.create_superuser(
            "boss",
            "boss@shop.com",
            "Pass@1234",
        )

        self.client.force_login(admin_user)

    def test_admin_pages_load(self):

        pages = (
            "admin:user_admin_user_changelist",
            "admin:user_admin_user_add",
            "admin:user_admin_userpreference_changelist",
            "admin:user_admin_rolepolicy_changelist",
        )

        for page in pages:

            with self.subTest(page=page):

                response = self.client.get(reverse(page))

                self.assertEqual(response.status_code, 200)


class RoleResolutionTests(TestCase):

    def test_superuser_is_admin(self):

        user = User.objects.create_superuser(
            "boss",
            "boss@shop.com",
            "Pass@1234",
        )

        self.assertEqual(user.role, Role.ADMIN)

    def test_user_without_group_has_no_role(self):

        self.assertIsNone(make_user("nobody").role)

    def test_role_comes_from_group(self):

        self.assertEqual(
            make_user("meena", Role.CASHIER).role,
            Role.CASHIER,
        )

    def test_highest_privilege_wins(self):

        user = make_user("meena", Role.CASHIER)

        user.groups.add(
            Group.objects.get(name=Role.ACCOUNTANT)
        )

        self.assertEqual(user.role, Role.ACCOUNTANT)

    def test_unrelated_groups_are_ignored(self):

        user = make_user("meena")

        user.groups.add(
            Group.objects.create(name="Interns")
        )

        self.assertIsNone(user.role)

    def test_role_is_cached_per_user_instance(self):

        user = make_user("meena", Role.CASHIER)

        with self.assertNumQueries(1):

            self.assertEqual(user.role, Role.CASHIER)
            self.assertEqual(user.role, Role.CASHIER)


class DiscountLimitTests(TestCase):

    def set_limit(self, role, percent):

        RolePolicy.objects.filter(
            group__name=role
        ).update(
            max_discount_percent=Decimal(percent)
        )

    def test_admin_has_no_discount_limit(self):

        admin = make_user("admin1", Role.ADMIN)

        self.assertIsNone(admin.max_discount_percent)
        self.assertTrue(admin.can_give_discount(100))

    def test_cashier_discount_limit(self):

        self.set_limit(Role.CASHIER, "5")

        cashier = make_user("cashier1", Role.CASHIER)

        self.assertTrue(cashier.can_give_discount(5))
        self.assertTrue(cashier.can_give_discount("4.99"))
        self.assertFalse(cashier.can_give_discount("5.01"))

    def test_roles_have_separate_discount_limits(self):

        self.set_limit(Role.ACCOUNTANT, "10")
        self.set_limit(Role.CASHIER, "5")

        accountant = make_user("acc1", Role.ACCOUNTANT)
        cashier = make_user("cashier1", Role.CASHIER)

        self.assertEqual(
            accountant.max_discount_percent,
            Decimal("10"),
        )

        self.assertEqual(
            cashier.max_discount_percent,
            Decimal("5"),
        )

    def test_default_discount_limit_is_zero(self):

        cashier = make_user("cashier1", Role.CASHIER)

        self.assertEqual(
            cashier.max_discount_percent,
            Decimal("0"),
        )

        self.assertFalse(cashier.can_give_discount("0.01"))

    def test_user_without_role_cannot_give_discount(self):

        user = make_user("nobody")

        self.assertFalse(user.can_give_discount("0.01"))

    def test_missing_policy_means_zero_discount(self):

        RolePolicy.objects.filter(
            group__name=Role.CASHIER
        ).delete()

        cashier = make_user("cashier1", Role.CASHIER)

        self.assertEqual(
            cashier.max_discount_percent,
            Decimal("0"),
        )


class RolePolicyTests(TestCase):

    def test_three_application_roles_exist(self):

        names = Group.objects.filter(
            name__in=Role.ALL
        ).values_list(
            "name",
            flat=True,
        )

        self.assertCountEqual(names, Role.ALL)

    def test_only_limited_roles_have_policies(self):

        names = RolePolicy.objects.values_list(
            "group__name",
            flat=True,
        )

        self.assertCountEqual(
            names,
            [Role.ACCOUNTANT, Role.CASHIER],
        )

    def test_form_validation_rejects_invalid_discount(self):

        policy = RolePolicy.objects.get(
            group__name=Role.CASHIER
        )

        for value in ("-1", "100.01"):

            with self.subTest(value=value):

                policy.max_discount_percent = Decimal(value)

                with self.assertRaises(ValidationError):
                    policy.full_clean()

    def test_database_rejects_invalid_discount(self):

        with self.assertRaises(IntegrityError), transaction.atomic():

            RolePolicy.objects.filter(
                group__name=Role.CASHIER
            ).update(
                max_discount_percent=Decimal("101")
            )


class RoleRequiredTests(TestCase):

    def setUp(self):

        @role_required(Role.ADMIN, Role.ACCOUNTANT)
        def sample_view(request):

            return HttpResponse("ok")

        self.view = sample_view

    def call_view(self, user):

        request = RequestFactory().get("/")
        request.user = user

        return self.view(request)

    def test_allowed_roles_can_access(self):

        for role in (Role.ADMIN, Role.ACCOUNTANT):

            with self.subTest(role=role):

                user = make_user(f"user_{role}", role)
                response = self.call_view(user)

                self.assertEqual(response.status_code, 200)

    def test_other_roles_receive_403(self):

        user = make_user("cashier1", Role.CASHIER)

        with self.assertRaises(PermissionDenied):
            self.call_view(user)

    def test_user_without_role_receives_403(self):

        with self.assertRaises(PermissionDenied):
            self.call_view(make_user("nobody"))

    def test_anonymous_user_is_redirected(self):

        response = self.call_view(AnonymousUser())

        self.assertEqual(response.status_code, 302)


class RoleRequiredMixinTests(TestCase):

    class AdminOnlyView(RoleRequiredMixin, View):

        allowed_roles = (Role.ADMIN,)

        def get(self, request):

            return HttpResponse("ok")

    def call_view(self, user):

        request = RequestFactory().get("/")
        request.user = user

        return self.AdminOnlyView.as_view()(request)

    def test_admin_can_access(self):

        user = make_user("admin1", Role.ADMIN)

        response = self.call_view(user)

        self.assertEqual(response.status_code, 200)

    def test_other_role_receives_403(self):

        user = make_user("cashier1", Role.CASHIER)

        with self.assertRaises(PermissionDenied):
            self.call_view(user)

    def test_anonymous_user_is_redirected(self):

        response = self.call_view(AnonymousUser())

        self.assertEqual(response.status_code, 302)


class AdminRequiredTests(TestCase):

    def setUp(self):
        self.admin = make_user("admin_c1", Role.ADMIN)
        self.superuser = User.objects.create_superuser(
            "superadmin_c1",
            "superadmin_c1@shop.com",
            "Pass@1234",
        )
        self.accountant = make_user(
            "accountant_c1",
            Role.ACCOUNTANT,
        )
        self.cashier = make_user(
            "cashier_c1",
            Role.CASHIER,
        )
        self.no_role_user = make_user("norole_c1")

    def test_admin_can_access(self):
        self.client.force_login(self.admin)

        response = self.client.get(
            reverse("user_admin:user_list")
        )

        self.assertEqual(response.status_code, 200)

    def test_superuser_can_access(self):
        self.client.force_login(self.superuser)

        response = self.client.get(
            reverse("user_admin:user_list")
        )

        self.assertEqual(response.status_code, 200)

    def test_accountant_receives_403(self):
        self.client.force_login(self.accountant)

        response = self.client.get(
            reverse("user_admin:user_list")
        )

        self.assertEqual(response.status_code, 403)

    def test_cashier_receives_403(self):
        self.client.force_login(self.cashier)

        response = self.client.get(
            reverse("user_admin:user_list")
        )

        self.assertEqual(response.status_code, 403)

    def test_user_without_role_receives_403(self):
        self.client.force_login(self.no_role_user)

        response = self.client.get(
            reverse("user_admin:user_list")
        )

        self.assertEqual(response.status_code, 403)

    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(
            reverse("user_admin:user_list")
        )

        self.assertRedirects(
            response,
            reverse("user_admin:login")
            + "?next="
            + reverse("user_admin:user_list"),
            fetch_redirect_response=False,
        )


    def test_admin_cannot_deactivate_own_account(self):
        self.client.force_login(self.admin)

        response = self.client.post(
            reverse(
                "user_admin:user_toggle",
                args=[self.admin.pk],
            )
        )

        self.admin.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertTrue(self.admin.is_active)

    def test_admin_can_deactivate_another_user(self):
        self.client.force_login(self.admin)
        target_user = make_user("target_c3", Role.CASHIER)

        response = self.client.post(
            reverse(
                "user_admin:user_toggle",
                args=[target_user.pk],
            )
        )

        target_user.refresh_from_db()

        self.assertEqual(response.status_code, 302)
        self.assertFalse(target_user.is_active)

class LoginLockoutTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="locktest",
            email="locktest@shop.com",
            password="Pass@1234",
        )

    def test_account_locks_after_five_failed_attempts(self):

        for _ in range(5):
            self.user.register_failed_login()

        self.user.refresh_from_db()

        self.assertEqual(
            self.user.failed_login_attempts,
            5,
        )
        self.assertTrue(self.user.is_locked())
        self.assertIsNotNone(self.user.locked_until)


    def test_failed_attempts_are_not_incremented_during_active_lock(self):

        for _ in range(5):
            self.user.register_failed_login()

        self.user.refresh_from_db()
        original_attempts = self.user.failed_login_attempts

        self.user.register_failed_login()
        self.user.refresh_from_db()

        self.assertEqual(
            self.user.failed_login_attempts,
            original_attempts,
        )
        self.assertTrue(self.user.is_locked())

    def test_failed_attempt_counter_resets_after_lock_expiry(self):

        for _ in range(5):
            self.user.register_failed_login()

        self.user.locked_until = (
            timezone.now() - timedelta(seconds=1)
        )
        self.user.save(update_fields=["locked_until"])

        self.user.register_failed_login()
        self.user.refresh_from_db()

        self.assertEqual(
            self.user.failed_login_attempts,
            1,
        )
        self.assertFalse(self.user.is_locked())
        self.assertIsNone(self.user.locked_until)


class BackupDownloadTests(TestCase):

    def setUp(self):
        self.admin = make_user("backup_admin", Role.ADMIN)
        self.client.force_login(self.admin)

    def test_sqlite_backup_download_success(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            db_path = Path(temp_dir) / "test.sqlite3"

            db = sqlite3.connect(db_path)

            try:
                db.execute(
                    "CREATE TABLE backup_test (id INTEGER)"
                )
                db.execute(
                    "INSERT INTO backup_test VALUES (1)"
                )
            finally:
                db.close()

            databases = {
                "default": {
                    "ENGINE": "django.db.backends.sqlite3",
                    "NAME": str(db_path),
                }
            }

            with patch(
                "apps.user_admin.views.settings.DATABASES",
                databases,
            ):
                response = self.client.get(
                    reverse("user_admin:backup")
                )

            self.assertEqual(response.status_code, 200)
            self.assertEqual(
                response["Content-Type"],
                "application/vnd.sqlite3",
            )
            self.assertIn(
                "attachment;",
                response["Content-Disposition"],
            )

            self.assertTrue(
                BackupLog.objects.filter(
                    created_by=self.admin,
                    status=BackupLog.Status.SUCCESS,
                ).exists()
            )

    def test_backup_rejects_unsupported_database(self):
        databases = {
            "default": {
                "ENGINE": "django.db.backends.mysql",
                "NAME": "billing",
            }
        }

        with patch(
            "apps.user_admin.views.settings.DATABASES",
            databases,
        ):
            response = self.client.get(
                reverse("user_admin:backup")
            )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
    BackupLog.objects.filter(
        created_by=self.admin,
        status=BackupLog.Status.FAILED,
    ).exists()
)
    def test_backup_handles_missing_database_file(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            missing_path = Path(temp_dir) / "missing.sqlite3"

            databases = {
                "default": {
                    "ENGINE": "django.db.backends.sqlite3",
                    "NAME": str(missing_path),
                }
            }

            with patch(
                "apps.user_admin.views.settings.DATABASES",
                databases,
            ):
                response = self.client.get(
                    reverse("user_admin:backup")
                )

        self.assertEqual(response.status_code, 302)
        self.assertTrue(
    BackupLog.objects.filter(
        created_by=self.admin,
        status=BackupLog.Status.FAILED,
    ).exists()
)

class RestoreDatabaseTests(TestCase):

    def setUp(self):
        self.admin = make_user("restore_admin", Role.ADMIN)
        self.client.force_login(self.admin)

        self.url = reverse("user_admin:backup_restore")

        self.valid_sql = (
            b"-- MySQL dump\n"
            b"-- Test backup file\n"
        )

    def make_upload(self, content=None, filename="backup.sql"):
        if content is None:
            content = self.valid_sql

        return SimpleUploadedFile(
            filename,
            content,
            content_type="application/sql",
        )

    @patch.dict(os.environ, {"BILLING_ALLOW_DATABASE_RESTORE": "0"})
    def test_restore_is_disabled_by_default(self):

        response = self.client.post(self.url)

        self.assertEqual(response.status_code, 302)

        self.assertFalse(
            BackupLog.objects.filter(
                created_by=self.admin,
            ).exists()
        )

    @patch.dict(os.environ, {"BILLING_ALLOW_DATABASE_RESTORE": "1"})
    @patch("apps.user_admin.views._mysql_dump_bytes")
    def test_restore_rejects_invalid_sql(self, mock_dump):

        mock_dump.return_value = self.valid_sql

        invalid_sql = (
            b"-- MySQL dump\n"
            b"USE another_database;\n"
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            with override_settings(BASE_DIR=Path(temp_dir)):

                response = self.client.post(
                    self.url,
                    {
                        "confirmation": "RESTORE",
                        "backup_file": self.make_upload(invalid_sql),
                    },
                )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            BackupLog.objects.filter(
                created_by=self.admin,
                status=BackupLog.Status.FAILED,
            ).exists()
        )

    @patch.dict(os.environ, {"BILLING_ALLOW_DATABASE_RESTORE": "1"})
    @patch("apps.user_admin.views._mysql_executable")
    @patch("apps.user_admin.views._mysql_dump_bytes")
    @patch("apps.user_admin.views.subprocess.run")
    def test_restore_success(
        self,
        mock_run,
        mock_dump,
        mock_executable,
    ):

        mock_dump.return_value = self.valid_sql
        mock_executable.return_value = "mysql.exe"

        mock_run.return_value = subprocess.CompletedProcess(
            args=["mysql.exe"],
            returncode=0,
            stdout=b"",
            stderr=b"",
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            with override_settings(BASE_DIR=Path(temp_dir)):

                response = self.client.post(
                    self.url,
                    {
                        "confirmation": "RESTORE",
                        "backup_file": self.make_upload(),
                    },
                )

                safety_directory = (
                    Path(temp_dir) / "private_backups"
                )

                safety_files = list(
                    safety_directory.glob("pre_restore_*.sql")
                )

                self.assertEqual(len(safety_files), 1)
                self.assertEqual(
                    safety_files[0].read_bytes(),
                    self.valid_sql,
                )

        self.assertEqual(response.status_code, 302)
        mock_run.assert_called_once()

        self.assertTrue(
            BackupLog.objects.filter(
                created_by=self.admin,
                status=BackupLog.Status.SUCCESS,
            ).exists()
        )

    @patch.dict(os.environ, {"BILLING_ALLOW_DATABASE_RESTORE": "1"})
    @patch("apps.user_admin.views._mysql_executable")
    @patch("apps.user_admin.views._mysql_dump_bytes")
    @patch("apps.user_admin.views.subprocess.run")
    def test_restore_failure_is_logged(
        self,
        mock_run,
        mock_dump,
        mock_executable,
    ):

        mock_dump.return_value = self.valid_sql
        mock_executable.return_value = "mysql.exe"

        mock_run.return_value = subprocess.CompletedProcess(
            args=["mysql.exe"],
            returncode=1,
            stdout=b"",
            stderr=b"Mock restore failure",
        )

        with tempfile.TemporaryDirectory() as temp_dir:
            with override_settings(BASE_DIR=Path(temp_dir)):

                response = self.client.post(
                    self.url,
                    {
                        "confirmation": "RESTORE",
                        "backup_file": self.make_upload(),
                    },
                )

        self.assertEqual(response.status_code, 302)

        self.assertTrue(
            BackupLog.objects.filter(
                created_by=self.admin,
                status=BackupLog.Status.FAILED,
            ).exists()
        )
