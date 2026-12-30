
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import AbstractUser, Group
from django.core.validators import (
    MaxValueValidator,
    MinValueValidator,
)
from django.db import models
from django.utils import timezone
from django.utils.functional import cached_property

from .roles import Role
import uuid


class User(AbstractUser):

    email = models.EmailField(
        "email address",
        unique=True,
    )

    phone = models.CharField(
        max_length=15,
        unique=True,
        null=True,
        blank=True,
    )

    failed_login_attempts = models.PositiveSmallIntegerField(
        default=0,
    )

    locked_until = models.DateTimeField(
        null=True,
        blank=True,
    )

    REQUIRED_FIELDS = ["email"]

    def save(self, *args, **kwargs):

        self.phone = self.phone or None

        super().save(*args, **kwargs)

    def __str__(self):

        return self.get_full_name() or self.username

    @cached_property
    def role(self):

        if self.is_superuser:
            return Role.ADMIN

        group_names = set(
            self.groups.values_list("name", flat=True)
        )

        return next(
            (
                role
                for role in Role.ALL
                if role in group_names
            ),
            None,
        )

    @property
    def max_discount_percent(self):

        if self.role == Role.ADMIN:
            return None

        policy = RolePolicy.objects.filter(
            group__name=self.role
        ).values_list(
            "max_discount_percent",
            flat=True,
        ).first()

        return policy if policy is not None else Decimal("0")

    def can_give_discount(self, percent):

        limit = self.max_discount_percent

        if limit is None:
            return True

        return Decimal(str(percent)) <= limit


    def is_locked(self):

        return bool(
            self.locked_until
            and self.locked_until > timezone.now()
        )

    def register_failed_login(self):

        now = timezone.now()


        if self.locked_until and self.locked_until > now:
            return True


        if self.locked_until and self.locked_until <= now:
            self.failed_login_attempts = 0
            self.locked_until = None

        self.failed_login_attempts += 1


        if self.failed_login_attempts >= 5:
            self.locked_until = now + timedelta(minutes=15)

        self.save(
            update_fields=[
                "failed_login_attempts",
                "locked_until",
            ]
        )

        return self.is_locked()

    def reset_login_failures(self):

        if self.failed_login_attempts or self.locked_until:

            self.failed_login_attempts = 0
            self.locked_until = None

            self.save(
                update_fields=[
                    "failed_login_attempts",
                    "locked_until",
                ]
            )



class UserPreference(models.Model):

    class Language(models.TextChoices):

        ENGLISH = "en", "English"
        TAMIL = "ta", "Tamil"

    class Theme(models.TextChoices):

        LIGHT = "light", "Light"
        DARK = "dark", "Dark"

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="preference",
    )

    language = models.CharField(
        max_length=2,
        choices=Language.choices,
        default=Language.ENGLISH,
    )

    theme = models.CharField(
        max_length=5,
        choices=Theme.choices,
        default=Theme.LIGHT,
    )

    def __str__(self):

        return f"Preference of {self.user}"


class RolePolicy(models.Model):

    group = models.OneToOneField(
        Group,
        on_delete=models.CASCADE,
        related_name="policy",
    )

    max_discount_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0"),
        validators=[
            MinValueValidator(Decimal("0")),
            MaxValueValidator(Decimal("100")),
        ],
    )

    class Meta:

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    max_discount_percent__range=(0, 100)
                ),
                name="role_policy_discount_between_0_and_100",
            ),
        ]

    def __str__(self):

        return f"{self.group.name} policy"


class ShopProfile(models.Model):

    business_name = models.CharField(
        max_length=160,
        default="My Shop",
    )

    address = models.TextField(
        blank=True,
    )

    gstin = models.CharField(
        max_length=15,
        blank=True,
    )

    logo = models.ImageField(
        upload_to="shop/logo/",
        blank=True,
        null=True,
    )

    upi_id = models.CharField(
        max_length=120,
        blank=True,
    )

    bank_name = models.CharField(
        max_length=120,
        blank=True,
    )

    bank_account_name = models.CharField(
        max_length=120,
        blank=True,
    )

    bank_account_number = models.CharField(
        max_length=40,
        blank=True,
    )

    ifsc_code = models.CharField(
        max_length=15,
        blank=True,
    )

    updated_at = models.DateTimeField(
        auto_now=True,
    )

    def __str__(self):

        return self.business_name


class InvoiceSettings(models.Model):

    shop = models.OneToOneField(
        ShopProfile,
        on_delete=models.CASCADE,
        related_name="invoice_settings",
    )

    invoice_prefix = models.CharField(
        max_length=20,
        default="INV",
    )

    next_number = models.PositiveIntegerField(
        default=1,
    )

    default_tax_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0"),
        validators=[
            MinValueValidator(Decimal("0")),
            MaxValueValidator(Decimal("100")),
        ],
    )

    terms = models.TextField(
        blank=True,
    )

    footer_text = models.CharField(
        max_length=255,
        blank=True,
    )

    def __str__(self):

        return f"{self.shop.business_name} invoice settings"


class AuditLog(models.Model):

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    username = models.CharField(
        max_length=150,
        blank=True,
    )

    action = models.CharField(
        max_length=40,
    )

    module = models.CharField(
        max_length=40,
    )

    object_type = models.CharField(
        max_length=100,
        blank=True,
    )

    object_id = models.CharField(
        max_length=64,
        blank=True,
    )

    details = models.JSONField(
        default=dict,
        blank=True,
    )

    ip_address = models.GenericIPAddressField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    class Meta:

        ordering = ["-created_at"]

    def __str__(self):

        return (
            f"{self.action} - {self.module} - "
            f"{self.created_at:%Y-%m-%d %H:%M}"
        )


class BackupLog(models.Model):

    class Status(models.TextChoices):

        SUCCESS = "SUCCESS", "Success"
        FAILED = "FAILED", "Failed"

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
    )

    filename = models.CharField(
        max_length=255,
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
    )

    message = models.TextField(
        blank=True,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    def __str__(self):

        return f"{self.filename} - {self.status}"



class PasswordResetOTP(models.Model):

    user = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name="password_reset_otps",
    )

    otp_hash = models.CharField(
        max_length=128,
    )

    expires_at = models.DateTimeField()

    attempts = models.PositiveSmallIntegerField(
        default=0,
    )

    is_used = models.BooleanField(
        default=False,
    )

    created_at = models.DateTimeField(
        auto_now_add=True,
    )

    def is_expired(self):
        return timezone.now() >= self.expires_at

    def __str__(self):
        return f"Password OTP - {self.user.email}"
