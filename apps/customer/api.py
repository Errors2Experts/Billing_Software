
"""Authenticated JSON endpoints for Module 2."""

import json
from decimal import Decimal, InvalidOperation

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.http import require_http_methods

from .forms import CustomerForm, SupplierForm, OfferForm
from .models import (
    Customer,
    CustomerLedgerEntry,
    Supplier,
    Offer,
    LoyaltyTransaction,
    LoyaltyService,
)
from .permissions import customer_add_required, module_write_required


def read_payload(request):
    if request.content_type == "application/json":
        try:
            return json.loads(request.body or b"{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            return None
    return request.POST


def form_errors(form):
    return {
        field: [error["message"] for error in errors]
        for field, errors in form.errors.get_json_data().items()
    }


def customer_data(customer):
    return {
        "id": customer.pk,
        "name": customer.name,
        "phone": customer.phone,
        "email": customer.email,
        "address": customer.address,
        "gstin": customer.gstin,
        "customer_type": customer.customer_type,
        "is_active": customer.is_active,
        "outstanding_balance": str(customer.outstanding_balance),
    }


def supplier_data(supplier):
    return {
        "id": supplier.pk,
        "name": supplier.name,
        "contact_person": supplier.contact_person,
        "phone": supplier.phone,
        "email": supplier.email,
        "address": supplier.address,
        "gstin": supplier.gstin,
        "opening_balance": str(supplier.opening_balance),
        "is_active": supplier.is_active,
    }


def offer_data(offer):
    return {
        "id": offer.pk,
        "name": offer.name,
        "description": offer.description,
        "discount_type": offer.discount_type,
        "discount_value": str(offer.discount_value),
        "minimum_bill_value": str(offer.minimum_bill_value),
        "starts_at": offer.starts_at.isoformat() if offer.starts_at else None,
        "ends_at": offer.ends_at.isoformat() if offer.ends_at else None,
        "is_active": offer.is_active,
        "product_ids": offer.product_ids,
        "category_ids": offer.category_ids,
    }


@login_required
@require_http_methods(["GET", "POST"])
@customer_add_required
def customers_api(request):
    if request.method == "GET":
        customers = Customer.objects.all().order_by("id")
        return JsonResponse(
            {"customers": [customer_data(c) for c in customers]}
        )

    data = read_payload(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON."}, status=400)

    form = CustomerForm(data)
    if not form.is_valid():
        return JsonResponse({"errors": form_errors(form)}, status=400)

    customer = form.save()
    return JsonResponse(
        {"message": "Customer created.", "customer": customer_data(customer)},
        status=201,
    )


@login_required
@require_http_methods(["PUT", "PATCH", "POST"])
@module_write_required
def customer_update_api(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    data = read_payload(request)

    if data is None:
        return JsonResponse({"error": "Invalid JSON."}, status=400)

    form = CustomerForm(data, instance=customer)
    if not form.is_valid():
        return JsonResponse({"errors": form_errors(form)}, status=400)

    customer = form.save()
    return JsonResponse(
        {"message": "Customer updated.", "customer": customer_data(customer)}
    )


@login_required
@require_http_methods(["GET"])
def customer_history_api(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    entries = customer.ledger_entries.order_by("-entry_date", "-id")

    history = [
        {
            "id": entry.pk,
            "entry_date": entry.entry_date.isoformat(),
            "entry_type": entry.entry_type,
            "reference": entry.reference,
            "description": entry.description,
            "payment_status": entry.payment_status,
            "debit": str(entry.debit),
            "credit": str(entry.credit),
        }
        for entry in entries
    ]

    return JsonResponse({"customer_id": customer.pk, "history": history})


@login_required
@require_http_methods(["GET"])
def customer_ledger_api(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    entries = customer.ledger_entries.order_by("-entry_date", "-id")

    return JsonResponse({
        "customer_id": customer.pk,
        "outstanding_balance": str(customer.outstanding_balance),
        "entries": [
            {
                "id": entry.pk,
                "date": entry.entry_date.isoformat(),
                "type": entry.entry_type,
                "reference": entry.reference,
                "debit": str(entry.debit),
                "credit": str(entry.credit),
            }
            for entry in entries
        ],
    })


@login_required
@require_http_methods(["GET", "POST"])
@module_write_required
def suppliers_api(request):
    if request.method == "GET":
        suppliers = Supplier.objects.all().order_by("id")
        return JsonResponse(
            {"suppliers": [supplier_data(s) for s in suppliers]}
        )

    data = read_payload(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON."}, status=400)

    form = SupplierForm(data)
    if not form.is_valid():
        return JsonResponse({"errors": form_errors(form)}, status=400)

    supplier = form.save()
    return JsonResponse(
        {"message": "Supplier created.", "supplier": supplier_data(supplier)},
        status=201,
    )


@login_required
@require_http_methods(["PUT", "PATCH", "POST"])
@module_write_required
def supplier_update_api(request, pk):
    supplier = get_object_or_404(Supplier, pk=pk)
    data = read_payload(request)

    if data is None:
        return JsonResponse({"error": "Invalid JSON."}, status=400)

    form = SupplierForm(data, instance=supplier)
    if not form.is_valid():
        return JsonResponse({"errors": form_errors(form)}, status=400)

    supplier = form.save()
    return JsonResponse(
        {"message": "Supplier updated.", "supplier": supplier_data(supplier)}
    )


@login_required
@require_http_methods(["GET", "POST"])
@module_write_required
def offers_api(request):
    if request.method == "GET":
        offers = Offer.objects.all().order_by("id")
        return JsonResponse({"offers": [offer_data(o) for o in offers]})

    data = read_payload(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON."}, status=400)

    form = OfferForm(data)
    if not form.is_valid():
        return JsonResponse({"errors": form_errors(form)}, status=400)

    offer = form.save()
    return JsonResponse(
        {"message": "Offer created.", "offer": offer_data(offer)},
        status=201,
    )


@login_required
@require_http_methods(["PUT", "PATCH", "POST"])
@module_write_required
def offer_update_api(request, pk):
    offer = get_object_or_404(Offer, pk=pk)
    data = read_payload(request)

    if data is None:
        return JsonResponse({"error": "Invalid JSON."}, status=400)

    form = OfferForm(data, instance=offer)
    if not form.is_valid():
        return JsonResponse({"errors": form_errors(form)}, status=400)

    offer = form.save()
    return JsonResponse(
        {"message": "Offer updated.", "offer": offer_data(offer)}
    )


@login_required
@require_http_methods(["GET"])
def customer_loyalty_api(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    transactions = customer.loyalty_transactions.order_by("-created_at", "-id")

    return JsonResponse({
        "customer_id": customer.pk,
        "balance": str(LoyaltyService.balance(customer)),
        "transactions": [
            {
                "id": item.pk,
                "type": item.transaction_type,
                "points": str(item.points),
                "reference": item.reference,
                "notes": item.notes,
                "expires_on": item.expires_on.isoformat() if item.expires_on else None,
                "created_at": item.created_at.isoformat(),
            }
            for item in transactions
        ],
    })


@login_required
@require_http_methods(["POST"])
@module_write_required
def loyalty_adjust_api(request):
    data = read_payload(request)
    if data is None:
        return JsonResponse({"error": "Invalid JSON."}, status=400)

    try:
        customer = Customer.objects.get(pk=data.get("customer_id"))
        points = Decimal(str(data.get("points", "")))
    except Customer.DoesNotExist:
        return JsonResponse({"error": "Customer not found."}, status=404)
    except (InvalidOperation, TypeError, ValueError):
        return JsonResponse({"error": "Enter valid loyalty points."}, status=400)

    try:
        transaction = LoyaltyService.adjust(
            customer=customer,
            points=points,
            notes=data.get("notes", "Manual adjustment"),
            user=request.user,
        )
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    return JsonResponse({
        "message": "Loyalty points adjusted.",
        "transaction_id": transaction.pk,
        "points": str(transaction.points),
        "balance": str(LoyaltyService.balance(customer)),
    }, status=201)
