
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models, transaction
from django.db.models import DecimalField, ExpressionWrapper, F, Sum
from django.utils import timezone


PHONE_VALIDATOR = RegexValidator(
    regex=r"^\+?[0-9]{7,15}$",
    message="Enter a valid phone number (7 to 15 digits).",
)

GSTIN_VALIDATOR = RegexValidator(
    regex=r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$",
    message="Enter a valid 15-character GSTIN.",
)


class Customer(models.Model):
    """Stores customer contact details and ledger information."""

    CUSTOMER_TYPES = [
        ("RETAIL", "Retail"),
        ("WHOLESALE", "Wholesale"),
        ("WALK_IN", "Walk-in"),
    ]

    name = models.CharField(max_length=150)
    phone = models.CharField(
        max_length=16,
        unique=True,
        null=True,
        blank=True,
        validators=[PHONE_VALIDATOR],
    )
    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)
    gstin = models.CharField(
        max_length=15,
        blank=True,
        validators=[GSTIN_VALIDATOR],
    )
    customer_type = models.CharField(
        max_length=12,
        choices=CUSTOMER_TYPES,
        default="RETAIL",
    )

    is_active = models.BooleanField(default=True)

    promotional_opt_in = models.BooleanField(default=False)
    email_opt_in = models.BooleanField(default=False)
    sms_opt_in = models.BooleanField(default=False)
    whatsapp_opt_in = models.BooleanField(default=False)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name", "id"]

    def __str__(self):
        return f"{self.name} ({self.phone or 'No phone'})"

    @property
    def outstanding_balance(self):
        """Returns total debit minus total credit."""

        expression = ExpressionWrapper(
            F("debit") - F("credit"),
            output_field=DecimalField(
                max_digits=14,
                decimal_places=2,
            ),
        )

        result = self.ledger_entries.aggregate(
            total=Sum(expression)
        )["total"]

        return result if result is not None else Decimal("0.00")


class CustomerLedgerEntry(models.Model):
    """Stores customer bills, payments and credit entries."""

    ENTRY_TYPES = [
        ("BILL", "Bill"),
        ("PAYMENT", "Payment"),
        ("CREDIT_NOTE", "Credit note"),
        ("ADJUSTMENT", "Adjustment"),
    ]

    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="ledger_entries",
    )

    entry_date = models.DateField(default=timezone.localdate)

    entry_type = models.CharField(
        max_length=20,
        choices=ENTRY_TYPES,
    )

    reference = models.CharField(max_length=80, blank=True)
    description = models.CharField(max_length=255, blank=True)

    payment_status = models.CharField(
        max_length=10,
        choices=[
            ("UNPAID", "Unpaid"),
            ("PARTIAL", "Partially paid"),
            ("PAID", "Paid"),
        ],
        default="UNPAID",
    )

    debit = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    credit = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["entry_date", "id"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(debit__gte=0),
                name="customer_ledger_debit_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(credit__gte=0),
                name="customer_ledger_credit_nonnegative",
            ),
            models.CheckConstraint(
                condition=models.Q(debit=0) | models.Q(credit=0),
                name="customer_ledger_not_both_debit_credit",
            ),
        ]

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.debit and self.credit:
            raise ValidationError(
                "A ledger entry cannot contain both debit and credit amounts."
            )


class Supplier(models.Model):
    """Stores supplier details."""

    name = models.CharField(max_length=150)
    contact_person = models.CharField(max_length=120, blank=True)

    phone = models.CharField(
        max_length=16,
        blank=True,
        validators=[PHONE_VALIDATOR],
    )

    email = models.EmailField(blank=True)
    address = models.TextField(blank=True)

    gstin = models.CharField(
        max_length=15,
        blank=True,
        validators=[GSTIN_VALIDATOR],
    )

    opening_balance = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )

    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name", "id"]

    def __str__(self):
        return self.name


class Offer(models.Model):
    """Stores promotional offers and discount rules."""

    class DiscountType(models.TextChoices):
        PERCENT = "PERCENT", "Percentage"
        FLAT = "FLAT", "Flat amount"

    name = models.CharField(max_length=120)
    description = models.TextField(blank=True)

    discount_type = models.CharField(
        max_length=8,
        choices=DiscountType.choices,
        default=DiscountType.PERCENT,
    )

    discount_value = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )

    minimum_bill_value = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )

    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    is_active = models.BooleanField(default=True)


    product_ids = models.JSONField(default=list, blank=True)
    category_ids = models.JSONField(default=list, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-starts_at"]

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.ends_at and self.starts_at:
            if self.ends_at <= self.starts_at:
                raise ValidationError({
                    "ends_at": "End date must be later than start date."
                })

        if (
            self.discount_type == self.DiscountType.PERCENT
            and self.discount_value > 100
        ):
            raise ValidationError({
                "discount_value": "Percentage discount cannot exceed 100."
            })

    def is_valid_now(self):
        now = timezone.now()

        return (
            self.is_active
            and self.starts_at <= now <= self.ends_at
        )

    def discount_for_bill(
        self,
        bill_total,
        product_ids=None,
        category_ids=None,
    ):
        """Checks whether the offer applies to a bill."""

        total = Decimal(str(bill_total))

        if not self.is_valid_now():
            return False, "Offer is inactive or outside its validity period."

        if total < self.minimum_bill_value:
            return False, "Minimum bill value not reached."

        selected_products = {
            str(value) for value in (product_ids or [])
        }
        selected_categories = {
            str(value) for value in (category_ids or [])
        }

        allowed_products = {
            str(value) for value in (self.product_ids or [])
        }
        allowed_categories = {
            str(value) for value in (self.category_ids or [])
        }

        if allowed_products or allowed_categories:
            product_match = selected_products.intersection(
                allowed_products
            )
            category_match = selected_categories.intersection(
                allowed_categories
            )

            if not (product_match or category_match):
                return False, (
                    "No selected product or category matches this offer."
                )

        if self.discount_type == self.DiscountType.FLAT:
            discount = self.discount_value
        else:
            discount = total * self.discount_value / Decimal("100")

        return True, min(discount, total).quantize(Decimal("0.01"))


class Coupon(models.Model):
    """Stores coupon codes and their usage limits."""

    class DiscountType(models.TextChoices):
        PERCENT = "PERCENT", "Percentage"
        FLAT = "FLAT", "Flat amount"

    code = models.CharField(max_length=40, unique=True)

    discount_type = models.CharField(
        max_length=8,
        choices=DiscountType.choices,
    )

    discount_value = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    minimum_bill_value = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal("0.00"),
        validators=[MinValueValidator(Decimal("0.00"))],
    )

    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()

    usage_limit = models.PositiveIntegerField(
        default=0,
        help_text="0 means unlimited",
    )

    usage_count = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True)

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)

    def clean(self):
        from django.core.exceptions import ValidationError

        if self.ends_at and self.starts_at:
            if self.ends_at <= self.starts_at:
                raise ValidationError({
                    "ends_at": "Coupon end date must be later than start date."
                })

        if (
            self.discount_type == self.DiscountType.PERCENT
            and self.discount_value > 100
        ):
            raise ValidationError({
                "discount_value": "Percentage discount cannot exceed 100."
            })

    def validate_for_bill(self, bill_total):
        total = Decimal(str(bill_total))
        now = timezone.now()

        if total <= 0:
            return False, "Bill amount must be greater than zero."

        if not self.is_active or not (
            self.starts_at <= now <= self.ends_at
        ):
            return False, "Coupon is inactive or outside its validity period."

        if total < self.minimum_bill_value:
            return False, "Minimum bill value not reached."

        if self.usage_limit and self.usage_count >= self.usage_limit:
            return False, "Coupon usage limit reached."

        if self.discount_type == self.DiscountType.FLAT:
            discount = self.discount_value
        else:
            discount = total * self.discount_value / Decimal("100")

        return True, min(discount, total).quantize(Decimal("0.01"))

    @classmethod
    @transaction.atomic
    def record_usage(
        cls,
        *,
        code,
        bill_reference,
        bill_total,
        customer=None,
    ):
        """Records coupon usage safely inside a database transaction."""

        coupon = cls.objects.select_for_update().get(
            code=code.strip().upper()
        )

        existing = CouponUsage.objects.filter(
            coupon=coupon,
            bill_reference=bill_reference,
        ).first()

        if existing:
            return existing

        valid, result = coupon.validate_for_bill(bill_total)

        if not valid:
            raise ValueError(result)

        usage = CouponUsage.objects.create(
            coupon=coupon,
            customer=customer,
            bill_reference=bill_reference,
            discount_amount=result,
        )

        coupon.usage_count = F("usage_count") + 1
        coupon.save(update_fields=["usage_count"])

        return usage


class CouponUsage(models.Model):
    """Tracks where and when a coupon was used."""

    coupon = models.ForeignKey(
        Coupon,
        on_delete=models.PROTECT,
        related_name="usages",
    )

    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="coupon_usages",
        null=True,
        blank=True,
    )

    bill_reference = models.CharField(max_length=80)

    discount_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    used_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["coupon", "bill_reference"],
                name="unique_coupon_per_bill",
            )
        ]


class LoyaltyRule(models.Model):

    name = models.CharField(
        max_length=100,
        default="Default loyalty rule",
    )

    spend_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        default=Decimal("100.00"),
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    points_per_spend = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("1.00"),
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    redemption_value_per_point = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        default=Decimal("1.00"),
        validators=[MinValueValidator(Decimal("0.01"))],
    )

    expiry_days = models.PositiveIntegerField(default=365)
    is_active = models.BooleanField(default=True)


class LoyaltyTransaction(models.Model):

    TRANSACTION_TYPES = [
        ("EARN", "Earn"),
        ("REDEEM", "Redeem"),
        ("ADJUST", "Adjust"),
        ("EXPIRE", "Expire"),
    ]

    customer = models.ForeignKey(
        Customer,
        on_delete=models.PROTECT,
        related_name="loyalty_transactions",
    )

    transaction_type = models.CharField(
        max_length=12,
        choices=TRANSACTION_TYPES,
    )

    points = models.DecimalField(
        max_digits=12,
        decimal_places=2,
    )

    reference = models.CharField(max_length=80, blank=True)

    expires_on = models.DateField(
        null=True,
        blank=True,
    )

    notes = models.CharField(max_length=255, blank=True)

    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "-id"]


class LoyaltyService:

    @staticmethod
    def balance(customer):
        """Returns the customer's available loyalty points."""

        today = timezone.localdate()

        active = (
            models.Q(expires_on__isnull=True)
            | models.Q(expires_on__gte=today)
        )

        earned = customer.loyalty_transactions.filter(
            transaction_type="EARN"
        ).filter(active).aggregate(
            total=Sum("points")
        )["total"] or Decimal("0.00")

        spent = customer.loyalty_transactions.filter(
            transaction_type="REDEEM"
        ).filter(active).aggregate(
            total=Sum("points")
        )["total"] or Decimal("0.00")

        adjustments = customer.loyalty_transactions.filter(
            transaction_type="ADJUST"
        ).filter(active).aggregate(
            total=Sum("points")
        )["total"] or Decimal("0.00")

        return earned + adjustments - spent

    @staticmethod
    def max_redeemable_points(bill_total):
        """Calculates the maximum points allowed for a bill."""

        bill_total = Decimal(str(bill_total))

        rule = LoyaltyRule.objects.filter(
            is_active=True
        ).order_by("id").first()

        value_per_point = (
            rule.redemption_value_per_point
            if rule
            else Decimal("1.00")
        )

        return (
            bill_total / value_per_point
        ).quantize(Decimal("0.01"))

    @staticmethod
    @transaction.atomic
    def earn(customer, amount, reference="", user=None):
        """Adds loyalty points after a qualifying purchase."""

        amount = Decimal(str(amount))

        if amount <= 0:
            raise ValueError("Bill amount must be greater than zero.")

        customer = Customer.objects.select_for_update().get(
            pk=customer.pk
        )

        if reference:
            existing = LoyaltyTransaction.objects.filter(
                customer=customer,
                transaction_type="EARN",
                reference=reference,
            ).first()

            if existing:
                return existing

        rule = LoyaltyRule.objects.filter(
            is_active=True
        ).order_by("id").first()

        if not rule or amount < rule.spend_amount:
            return None

        points = (
            amount / rule.spend_amount * rule.points_per_spend
        ).quantize(Decimal("0.01"))

        expiry = (
            timezone.localdate() + timedelta(days=rule.expiry_days)
            if rule.expiry_days
            else None
        )

        return LoyaltyTransaction.objects.create(
            customer=customer,
            transaction_type="EARN",
            points=points,
            reference=reference,
            expires_on=expiry,
            created_by=user,
        )

    @staticmethod
    @transaction.atomic
    def redeem(
        customer,
        points,
        reference="",
        user=None,
        bill_total=None,
    ):
        """Redeems available loyalty points for a bill."""

        points = Decimal(str(points))

        if points <= 0:
            raise ValueError("Points to redeem must be greater than zero.")

        customer = Customer.objects.select_for_update().get(
            pk=customer.pk
        )

        if reference:
            existing = customer.loyalty_transactions.filter(
                transaction_type="REDEEM",
                reference=reference,
            ).first()

            if existing:
                return existing

        if points > LoyaltyService.balance(customer):
            raise ValueError(
                "Redemption cannot exceed available loyalty points."
            )

        if bill_total is not None:
            bill_total = Decimal(str(bill_total))

            if bill_total < 0:
                raise ValueError("Bill value cannot be negative.")

            rule = LoyaltyRule.objects.filter(
                is_active=True
            ).order_by("id").first()

            value_per_point = (
                rule.redemption_value_per_point
                if rule
                else Decimal("1.00")
            )

            if points * value_per_point > bill_total:
                raise ValueError(
                    "Loyalty redemption cannot exceed the bill value."
                )

        today = timezone.localdate()

        earnings = customer.loyalty_transactions.filter(
            transaction_type="EARN"
        ).filter(
            models.Q(expires_on__isnull=True)
            | models.Q(expires_on__gte=today)
        )

        buckets = earnings.values(
            "expires_on"
        ).annotate(
            total=Sum("points")
        ).order_by(
            models.F("expires_on").asc(nulls_last=True)
        )

        remaining = points
        created = None

        for bucket in buckets:
            expiry = bucket["expires_on"]

            spent = customer.loyalty_transactions.filter(
                transaction_type="REDEEM",
                expires_on=expiry,
            ).aggregate(
                total=Sum("points")
            )["total"] or Decimal("0.00")

            adjusted = customer.loyalty_transactions.filter(
                transaction_type="ADJUST",
                expires_on=expiry,
            ).aggregate(
                total=Sum("points")
            )["total"] or Decimal("0.00")

            available = bucket["total"] + adjusted - spent

            if available <= 0:
                continue

            take = min(remaining, available)

            created = LoyaltyTransaction.objects.create(
                customer=customer,
                transaction_type="REDEEM",
                points=take,
                reference=reference,
                expires_on=expiry,
                created_by=user,
            )

            remaining -= take

            if remaining <= 0:
                break

        if remaining > 0:
            created = LoyaltyTransaction.objects.create(
                customer=customer,
                transaction_type="REDEEM",
                points=remaining,
                reference=reference,
                expires_on=None,
                created_by=user,
            )

        return created

    @staticmethod
    @transaction.atomic
    def adjust(
        customer,
        points,
        notes="Manual adjustment",
        user=None,
    ):
        """Adds or deducts loyalty points manually."""

        points = Decimal(str(points))

        if points == 0:
            raise ValueError("Adjustment cannot be zero.")

        customer = Customer.objects.select_for_update().get(
            pk=customer.pk
        )

        if points > 0:
            return LoyaltyTransaction.objects.create(
                customer=customer,
                transaction_type="ADJUST",
                points=points,
                notes=notes,
                created_by=user,
            )

        if abs(points) > LoyaltyService.balance(customer):
            raise ValueError(
                "Adjustment cannot exceed available points."
            )

        today = timezone.localdate()

        earnings = customer.loyalty_transactions.filter(
            transaction_type="EARN"
        ).filter(
            models.Q(expires_on__isnull=True)
            | models.Q(expires_on__gte=today)
        )

        buckets = earnings.values(
            "expires_on"
        ).annotate(
            total=Sum("points")
        ).order_by(
            models.F("expires_on").asc(nulls_last=True)
        )

        remaining = abs(points)
        created = None

        for bucket in buckets:
            expiry = bucket["expires_on"]

            spent = customer.loyalty_transactions.filter(
                transaction_type="REDEEM",
                expires_on=expiry,
            ).aggregate(
                total=Sum("points")
            )["total"] or Decimal("0.00")

            adjusted = customer.loyalty_transactions.filter(
                transaction_type="ADJUST",
                expires_on=expiry,
            ).aggregate(
                total=Sum("points")
            )["total"] or Decimal("0.00")

            available = bucket["total"] + adjusted - spent

            if available <= 0:
                continue

            take = min(remaining, available)

            created = LoyaltyTransaction.objects.create(
                customer=customer,
                transaction_type="ADJUST",
                points=-take,
                expires_on=expiry,
                notes=notes,
                created_by=user,
            )

            remaining -= take

            if remaining <= 0:
                break

        if remaining > 0:


            created = LoyaltyTransaction.objects.create(
                customer=customer,
                transaction_type="ADJUST",
                points=-remaining,
                expires_on=None,
                notes=notes,
                created_by=user,
            )

        return created
