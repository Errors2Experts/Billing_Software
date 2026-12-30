from django.contrib import admin

from .models import (
    Customer,
    CustomerLedgerEntry,
    Supplier,
    Offer,
    Coupon,
    CouponUsage,
    LoyaltyRule,
    LoyaltyTransaction,
)


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "phone",
        "customer_type",
        "is_active",
    )

    search_fields = (
        "name",
        "phone",
        "email",
        "gstin",
    )

    list_filter = (
        "customer_type",
        "is_active",
    )


admin.site.register([
    CustomerLedgerEntry,
    Supplier,
    Offer,
    Coupon,
    CouponUsage,
    LoyaltyRule,
    LoyaltyTransaction,

])
