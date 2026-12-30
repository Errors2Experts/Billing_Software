
from django.urls import path
from . import api, views

urlpatterns = [
    path(
        "api/customers/",
        api.customers_api,
        name="api_customers",
    ),
    path(
        "api/customers/<int:pk>/history/",
        api.customer_history_api,
        name="api_customer_history",
    ),
    path(
        "api/customers/<int:pk>/ledger/",
        api.customer_ledger_api,
        name="api_customer_ledger",
    ),
    path(
        "api/suppliers/",
        api.suppliers_api,
        name="api_suppliers",
    ),
    path(
        "api/offers/",
        api.offers_api,
        name="api_offers",
    ),
    path(
        "api/coupons/validate/",
        views.coupon_validate,
        name="api_coupon_validate",
    ),
    path(
        "api/customers/<int:pk>/loyalty/",
        api.customer_loyalty_api,
        name="api_customer_loyalty",
    ),
    path(
        "api/loyalty/adjust/",
        api.loyalty_adjust_api,
        name="api_loyalty_adjust",
    ),
]
