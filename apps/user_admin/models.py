from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import AbstractUser, Group
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils.functional import cached_property

from .roles import Role


# Create your models here.

class User(AbstractUser):
    email = models.EmailField("email address", unique=True)
    phone = models.CharField(max_length=15, unique=True, null=True, blank=True)

    REQUIRED_FIELDS = ["email"]

    def save(self, *args, **kwargs):

        self.phone = self.phone or None
        super().save(*args, **kwargs)

    def __str__(self):
        return self.get_full_name() or self.username

    @cached_property
    def role(self):

        """Highest-privilege role of the user, or None if no role is assigned."""
        if self.is_superuser:
            return Role.ADMIN
        assigned = set(self.groups.values_list("name", flat=True))
        return next((role for role in Role.All if role in assigned), None)

    @cached_property
    def max_discount_percent(self):
        """Highest discount (in percent) this user may give. None means no limit."""
        if self.role == Role.ADMIN:
            return None
        limit = (
            RolePolicy.objects.filter(group__name=self.role)
            .values_list("max_discount_percent", flat=True)
            .first()
        )
        
        return Decimal("0") if limit is None else limit

    def can_give_discount(self, percent):
        limit = self.max_discount_percent
        return limit is None or Decimal(str(percent)) <= limit

class UserPreference(models.Model):
    class Language(models.TextChoices):
        ENGLISH = "en", "English"
        TAMIL = "ta", "Tamil"

    class Theme(models.TextChoices):
        LIGHT = "light", "Light"
        DARK = "dark", "Dark"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, 
                                on_delete=models.CASCADE,
                                related_name="preference")     
    language = models.CharField(max_length=2, choices=Language.choices, default=Language.ENGLISH) 
    theme = models.CharField(max_length=5, choices=Theme.choices, default=Theme.LIGHT)

    def __str__(self):
        return f"Preference of {self.user}"


        
class RolePolicy(models.Model):
    group = models.OneToOneField(Group, on_delete=models.CASCADE, related_name="policy")
    max_discount_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=Decimal("0"),
        validators=[MinValueValidator(Decimal("0")), MaxValueValidator(Decimal("100"))],
        help_text="Highest discount, in percent, that users with this role may give.",
    )

    class Meta:
        verbose_name_plural = "role policies"
        constraints = [
            models.CheckConstraint(
                condition=models.Q(max_discount_percent__range=(0, 100)),
                name="role_policy_discount_between_0_and_100",
            )
        ]

    def __str__(self):
        return f"{self.group.name} policy"
