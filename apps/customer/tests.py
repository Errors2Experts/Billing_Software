from datetime import timedelta
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.urls import reverse

from .models import (
    Customer, CustomerLedgerEntry, Supplier, Offer, Coupon, CouponUsage,
    LoyaltyRule, LoyaltyService,
)


# Create your views here.


class CustomerModelTests(TestCase):
    def test_phone_number_must_be_unique(self):
        Customer.objects.create(name="First", phone="9876543210")
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Customer.objects.create(name="Second", phone="9876543210")

    def test_multiple_customers_can_have_blank_phone(self):
        Customer.objects.create(name="First", phone=None)
        Customer.objects.create(name="Second", phone=None)
        self.assertEqual(Customer.objects.count(), 2)

    def test_outstanding_balance_is_debit_minus_credit(self):
        customer = Customer.objects.create(name="Test Customer", phone="9876543211")
        CustomerLedgerEntry.objects.create(
            customer=customer, entry_type="BILL", debit=Decimal("500.00"),
            payment_status="PARTIAL",
        )
        CustomerLedgerEntry.objects.create(
            customer=customer, entry_type="PAYMENT", credit=Decimal("200.00"),
        )
        self.assertEqual(customer.outstanding_balance, Decimal("300.00"))
        self.assertEqual(customer.ledger_entries.get(entry_type="BILL").payment_status, "PARTIAL")

    def test_supplier_opening_balance_is_stored(self):
        supplier = Supplier.objects.create(name="Supplier One", opening_balance=Decimal("1250.00"))
        self.assertEqual(supplier.opening_balance, Decimal("1250.00"))


class OfferTests(TestCase):
    def setUp(self):
        now = timezone.now()
        self.offer = Offer.objects.create(
            name="Festival Offer",
            discount_type=Offer.DiscountType.PERCENT,
            discount_value=Decimal("10"),
            minimum_bill_value=Decimal("100"),
            starts_at=now - timedelta(days=1),
            ends_at=now + timedelta(days=1),
            product_ids=["101"],
            category_ids=["5"],
        )

    def test_offer_discount_for_selected_product(self):
        valid, discount = self.offer.discount_for_bill(Decimal("500"), product_ids=["101"])
        self.assertTrue(valid)
        self.assertEqual(discount, Decimal("50.00"))

    def test_offer_rejects_unmatched_product_and_category(self):
        valid, message = self.offer.discount_for_bill(Decimal("500"), product_ids=["999"])
        self.assertFalse(valid)
        self.assertIn("No selected product", message)

    def test_offer_rejects_bill_below_minimum(self):
        valid, message = self.offer.discount_for_bill(Decimal("50"), product_ids=["101"])
        self.assertFalse(valid)
        self.assertIn("Minimum", message)


class CouponTests(TestCase):
    def setUp(self):
        now = timezone.now()
        self.coupon = Coupon.objects.create(
            code="SAVE10", discount_type=Coupon.DiscountType.PERCENT,
            discount_value=Decimal("10"), minimum_bill_value=Decimal("100"),
            starts_at=now - timedelta(days=1), ends_at=now + timedelta(days=1),
            usage_limit=1,
        )

    def test_coupon_code_is_normalized(self):
        coupon = Coupon.objects.create(
            code="  save20 ", discount_type=Coupon.DiscountType.FLAT,
            discount_value=Decimal("20"), starts_at=timezone.now() - timedelta(days=1),
            ends_at=timezone.now() + timedelta(days=1),
        )
        self.assertEqual(coupon.code, "SAVE20")

    def test_percentage_discount_is_calculated(self):
        valid, discount = self.coupon.validate_for_bill(Decimal("500"))
        self.assertTrue(valid)
        self.assertEqual(discount, Decimal("50.00"))

    def test_flat_discount_does_not_exceed_bill_total(self):
        self.coupon.discount_type = Coupon.DiscountType.FLAT
        self.coupon.discount_value = Decimal("900")
        self.coupon.save()
        valid, discount = self.coupon.validate_for_bill(Decimal("500"))
        self.assertTrue(valid)
        self.assertEqual(discount, Decimal("500.00"))

    def test_coupon_usage_limit_is_enforced(self):
        self.coupon.usage_count = 1
        self.coupon.save(update_fields=["usage_count"])
        valid, message = self.coupon.validate_for_bill(Decimal("500"))
        self.assertFalse(valid)
        self.assertIn("usage limit", message.lower())

    def test_coupon_usage_is_idempotent_for_same_bill(self):
        first = Coupon.record_usage(
            code="SAVE10", bill_reference="INV-100", bill_total=Decimal("500")
        )
        second = Coupon.record_usage(
            code="SAVE10", bill_reference="INV-100", bill_total=Decimal("500")
        )
        self.assertEqual(first.pk, second.pk)
        self.coupon.refresh_from_db()
        self.assertEqual(self.coupon.usage_count, 1)

    def test_expired_coupon_is_rejected(self):
        self.coupon.ends_at = timezone.now() - timedelta(days=1)
        self.coupon.save()
        valid, message = self.coupon.validate_for_bill(Decimal("500"))
        self.assertFalse(valid)
        self.assertIn("validity", message)


class LoyaltyTests(TestCase):
    def setUp(self):
        self.customer = Customer.objects.create(name="Loyal Customer", phone="9876543212")
        self.rule = LoyaltyRule.objects.create(
            spend_amount=Decimal("100"), points_per_spend=Decimal("1"),
            redemption_value_per_point=Decimal("2"), expiry_days=365,
        )

    def test_points_are_earned_and_redeemed(self):
        LoyaltyService.earn(self.customer, Decimal("500"), reference="INV-001")
        self.assertEqual(LoyaltyService.balance(self.customer), Decimal("5.00"))
        LoyaltyService.redeem(self.customer, Decimal("2"), reference="INV-002", bill_total=Decimal("10"))
        self.assertEqual(LoyaltyService.balance(self.customer), Decimal("3.00"))

    def test_cannot_redeem_more_than_balance(self):
        with self.assertRaises(ValueError):
            LoyaltyService.redeem(self.customer, Decimal("2"))

    def test_cannot_redeem_more_than_bill_value(self):
        LoyaltyService.earn(self.customer, Decimal("500"), reference="INV-003")
        with self.assertRaises(ValueError):
            LoyaltyService.redeem(
                self.customer, Decimal("2"), reference="INV-004", bill_total=Decimal("3")
            )

    def test_earning_same_bill_reference_is_idempotent(self):
        first = LoyaltyService.earn(self.customer, Decimal("500"), reference="INV-005")
        second = LoyaltyService.earn(self.customer, Decimal("500"), reference="INV-005")
        self.assertEqual(first.pk, second.pk)
        self.assertEqual(LoyaltyService.balance(self.customer), Decimal("5.00"))

    def test_manual_adjustment_cannot_make_balance_negative(self):
        with self.assertRaises(ValueError):
            LoyaltyService.adjust(self.customer, Decimal("-1"))

    def test_expired_earned_points_are_excluded(self):
        from .models import LoyaltyTransaction
        expired = timezone.localdate() - timedelta(days=1)
        LoyaltyTransaction.objects.create(
            customer=self.customer, transaction_type="EARN",
            points=Decimal("10"), expires_on=expired,
        )
        self.assertEqual(LoyaltyService.balance(self.customer), Decimal("0.00"))

    def test_redemption_expires_with_the_earned_points(self):
        from .models import LoyaltyTransaction
        expired = timezone.localdate() - timedelta(days=1)
        LoyaltyTransaction.objects.create(
            customer=self.customer, transaction_type="EARN",
            points=Decimal("10"), expires_on=expired,
        )
        LoyaltyTransaction.objects.create(
            customer=self.customer, transaction_type="REDEEM",
            points=Decimal("4"), expires_on=expired,
        )
        self.assertEqual(LoyaltyService.balance(self.customer), Decimal("0.00"))


class CustomerRolePermissionTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.cashier = User.objects.create_user(username="m2_cashier",
        email="m2_cashier@test.com",
        password="TestPass123!",
)
        self.accountant = User.objects.create_user(
    username="m2_accountant",
    email="m2_accountant@test.com",
    password="TestPass123!",
)
        cashier_group, _ = Group.objects.get_or_create(name="Cashier")
        accountant_group, _ = Group.objects.get_or_create(name="Accountant")
        self.cashier.groups.add(cashier_group)
        self.accountant.groups.add(accountant_group)
        self.customer = Customer.objects.create(name="Permission Customer", phone="9876543213")

    def test_cashier_can_add_customer(self):
        self.client.force_login(self.cashier)
        response = self.client.post(reverse("customer:customer_add"), {
            "name": "New Walk-in", "customer_type": "WALK_IN",
            "phone": "9876543214", "email": "", "address": "", "gstin": "",
        })
        self.assertEqual(response.status_code, 302)
        self.assertTrue(Customer.objects.filter(name="New Walk-in").exists())

    def test_cashier_cannot_edit_customer(self):
        self.client.force_login(self.cashier)
        response = self.client.get(reverse("customer:customer_edit", args=[self.customer.pk]))
        self.assertEqual(response.status_code, 403)

    def test_accountant_can_edit_customer(self):
        self.client.force_login(self.accountant)
        response = self.client.get(reverse("customer:customer_edit", args=[self.customer.pk]))
        self.assertEqual(response.status_code, 200)

    def test_cashier_cannot_open_supplier_management(self):
        self.client.force_login(self.cashier)
        response = self.client.get(reverse("customer:supplier_list"))
        self.assertEqual(response.status_code, 403)
