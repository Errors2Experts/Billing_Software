
"""URL patterns for Module 2 customer management."""

from django.urls import path
from . import api, views

app_name = "customer"

urlpatterns = [
    # Customer pages
    path("", views.customer_list, name="customer_list"),
    path("add/", views.customer_add, name="customer_add"),
    path("<int:pk>/edit/", views.customer_edit, name="customer_edit"),
    path("<int:pk>/", views.customer_detail, name="customer_detail"),
    path("<int:pk>/ledger/", views.customer_ledger, name="customer_ledger"),
    path("<int:pk>/toggle/", views.customer_toggle, name="customer_toggle"),

    # Supplier pages
    path("suppliers/", views.supplier_list, name="supplier_list"),
    path("suppliers/add/", views.supplier_add, name="supplier_add"),
    path("suppliers/<int:pk>/edit/", views.supplier_edit, name="supplier_edit"),
    path("suppliers/<int:pk>/toggle/", views.supplier_toggle, name="supplier_toggle"),

    # Offer and coupon pages
    path("offers/", views.offer_list, name="offer_list"),
    path("offers/add/", views.offer_add, name="offer_add"),
    path("offers/<int:pk>/edit/", views.offer_edit, name="offer_edit"),
    path("coupons/add/", views.coupon_add, name="coupon_add"),
    path("coupons/<int:pk>/edit/", views.coupon_edit, name="coupon_edit"),

    # Loyalty pages
    path("loyalty/rules/", views.loyalty_rule, name="loyalty_rule"),
    path("loyalty/<int:pk>/", views.loyalty_statement, name="loyalty_statement"),
    path("loyalty/<int:pk>/adjust/", views.loyalty_adjust, name="loyalty_adjust"),

    # API endpoints
    path("api/customers/", api.customers_api, name="api_customers"),
    path("api/customers/<int:pk>/", api.customer_update_api, name="api_customer_update"),
    path("api/customers/<int:pk>/history/", api.customer_history_api, name="api_customer_history"),
    path("api/customers/<int:pk>/ledger/", api.customer_ledger_api, name="api_customer_ledger"),
    path("api/suppliers/", api.suppliers_api, name="api_suppliers"),
    path("api/suppliers/<int:pk>/", api.supplier_update_api, name="api_supplier_update"),
    path("api/offers/", api.offers_api, name="api_offers"),
    path("api/offers/<int:pk>/", api.offer_update_api, name="api_offer_update"),
    path("api/coupons/validate/", views.coupon_validate, name="api_coupon_validate"),
    path("api/customers/<int:pk>/loyalty/", api.customer_loyalty_api, name="api_customer_loyalty"),
    path("api/loyalty/adjust/", api.loyalty_adjust_api, name="api_loyalty_adjust"),
]
