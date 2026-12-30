
import json
from decimal import Decimal, InvalidOperation

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.user_admin.audit import Action, log_action
from .forms import CustomerForm, SupplierForm, OfferForm, CouponForm, LoyaltyRuleForm
from .models import Customer, CustomerLedgerEntry, Supplier, Offer, Coupon, LoyaltyRule, LoyaltyService
from .permissions import customer_add_required, module_write_required

# Create your views here.


@login_required
def customer_list(request):
    query = request.GET.get("q", "").strip()
    customers = Customer.objects.all()
    if query:
        customers = customers.filter(
            Q(name__icontains=query) | Q(phone__icontains=query) |
            Q(email__icontains=query) | Q(gstin__icontains=query)
        )
    return render(request, "customer/customer_list.html", {"customers": customers, "query": query})


@login_required
@customer_add_required
def customer_add(request):
    form = CustomerForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        customer = form.save()
        log_action(Action.CREATE, "customer", request=request, obj=customer)
        messages.success(request, "Customer added successfully.")
        return redirect("customer:customer_detail", pk=customer.pk)
    return render(request, "shared/form.html", {"form": form, "title": "Add Customer"})


@login_required
@module_write_required
def customer_edit(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    form = CustomerForm(request.POST or None, instance=customer)
    if request.method == "POST" and form.is_valid():
        customer = form.save()
        log_action(Action.UPDATE, "customer", request=request, obj=customer)
        messages.success(request, "Customer details updated.")
        return redirect("customer:customer_detail", pk=customer.pk)
    return render(request, "shared/form.html", {"form": form, "title": "Edit Customer"})


@login_required
def customer_detail(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    ledger = customer.ledger_entries.all()
    return render(request, "customer/customer_detail.html", {
        "customer": customer,
        "ledger": ledger[:20],
        "history": ledger.filter(entry_type="BILL")[:20],
        "loyalty_balance": LoyaltyService.balance(customer),
    })


@login_required
def customer_ledger(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    entries = list(customer.ledger_entries.all())
    running_balance = Decimal("0.00")
    for entry in entries:
        running_balance += entry.debit - entry.credit
        entry.running_balance = running_balance
    return render(request, "customer/customer_ledger.html", {
        "customer": customer, "entries": entries,
        "outstanding": customer.outstanding_balance,
    })


@login_required
@module_write_required
@require_POST
def customer_toggle(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    customer.is_active = not customer.is_active
    customer.save(update_fields=["is_active", "updated_at"])
    action = Action.ACTIVATE if customer.is_active else Action.DEACTIVATE
    log_action(action, "customer", request=request, obj=customer)
    messages.success(request, "Customer status updated.")
    return redirect("customer:customer_list")


@login_required
@module_write_required
def supplier_list(request):
    query = request.GET.get("q", "").strip()
    suppliers = Supplier.objects.all()
    if query:
        suppliers = suppliers.filter(
            Q(name__icontains=query) | Q(phone__icontains=query) |
            Q(gstin__icontains=query) | Q(contact_person__icontains=query)
        )
    return render(request, "customer/supplier_list.html", {"suppliers": suppliers, "query": query})


@login_required
@module_write_required
def supplier_add(request):
    form = SupplierForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        supplier = form.save()
        log_action(Action.CREATE, "supplier", request=request, obj=supplier)
        messages.success(request, "Supplier added successfully.")
        return redirect("customer:supplier_list")
    return render(request, "shared/form.html", {"form": form, "title": "Add Supplier"})


@login_required
@module_write_required
def supplier_edit(request, pk):
    supplier = get_object_or_404(Supplier, pk=pk)
    form = SupplierForm(request.POST or None, instance=supplier)
    if request.method == "POST" and form.is_valid():
        supplier = form.save()
        log_action(Action.UPDATE, "supplier", request=request, obj=supplier)
        messages.success(request, "Supplier updated successfully.")
        return redirect("customer:supplier_list")
    return render(request, "shared/form.html", {"form": form, "title": "Edit Supplier"})


@login_required
@module_write_required
@require_POST
def supplier_toggle(request, pk):
    supplier = get_object_or_404(Supplier, pk=pk)
    supplier.is_active = not supplier.is_active
    supplier.save(update_fields=["is_active"])
    log_action(Action.ACTIVATE if supplier.is_active else Action.DEACTIVATE, "supplier", request=request, obj=supplier)
    messages.success(request, "Supplier status updated.")
    return redirect("customer:supplier_list")


@login_required
@module_write_required
def offer_list(request):
    return render(request, "customer/offer_list.html", {
        "offers": Offer.objects.all(), "coupons": Coupon.objects.all(),
        "rules": LoyaltyRule.objects.all(),
    })


@login_required
@module_write_required
def offer_add(request):
    form = OfferForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        offer = form.save()
        log_action(Action.CREATE, "offer", request=request, obj=offer)
        messages.success(request, "Offer saved successfully.")
        return redirect("customer:offer_list")
    return render(request, "shared/form.html", {"form": form, "title": "Add Offer"})


@login_required
@module_write_required
def offer_edit(request, pk):
    offer = get_object_or_404(Offer, pk=pk)
    form = OfferForm(request.POST or None, instance=offer)
    if request.method == "POST" and form.is_valid():
        offer = form.save()
        log_action(Action.UPDATE, "offer", request=request, obj=offer)
        messages.success(request, "Offer updated successfully.")
        return redirect("customer:offer_list")
    return render(request, "shared/form.html", {"form": form, "title": "Edit Offer"})


@login_required
@module_write_required
def coupon_add(request):
    form = CouponForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        coupon = form.save()
        log_action(Action.CREATE, "coupon", request=request, obj=coupon)
        messages.success(request, "Coupon saved successfully.")
        return redirect("customer:offer_list")
    return render(request, "shared/form.html", {"form": form, "title": "Add Coupon"})


@login_required
@module_write_required
def coupon_edit(request, pk):
    coupon = get_object_or_404(Coupon, pk=pk)
    form = CouponForm(request.POST or None, instance=coupon)
    if request.method == "POST" and form.is_valid():
        coupon = form.save()
        log_action(Action.UPDATE, "coupon", request=request, obj=coupon)
        messages.success(request, "Coupon updated successfully.")
        return redirect("customer:offer_list")
    return render(request, "shared/form.html", {"form": form, "title": "Edit Coupon"})


@login_required
@module_write_required
def loyalty_rule(request):
    rule = LoyaltyRule.objects.order_by("id").first()
    form = LoyaltyRuleForm(request.POST or None, instance=rule)
    if request.method == "POST" and form.is_valid():
        saved = form.save()
        messages.success(request, "Loyalty settings saved successfully.")
        return redirect("customer:offer_list")
    return render(request, "shared/form.html", {"form": form, "title": "Loyalty Settings"})


@login_required
def loyalty_statement(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    return render(request, "customer/loyalty_statement.html", {
        "customer": customer,
        "transactions": customer.loyalty_transactions.all(),
        "balance": LoyaltyService.balance(customer),
    })


@login_required
@module_write_required
@require_POST
def loyalty_adjust(request, pk):
    customer = get_object_or_404(Customer, pk=pk)
    try:
        points = Decimal(request.POST.get("points", "0"))
        transaction = LoyaltyService.adjust(customer, points, request.POST.get("notes", "Manual adjustment"), request.user)
        log_action(Action.UPDATE, "customer_loyalty", request=request, obj=transaction)
    except (ValueError, TypeError, InvalidOperation) as error:
        messages.error(request, str(error))
    else:
        messages.success(request, "Loyalty points adjusted.")
    return redirect("customer:loyalty_statement", pk=pk)


@login_required
@require_POST
def coupon_validate(request):
    if request.content_type == "application/json":
        try:
            payload = json.loads(request.body or b"{}")
        except (json.JSONDecodeError, UnicodeDecodeError):
            return JsonResponse({"valid": False, "message": "Invalid JSON request."}, status=400)
    else:
        payload = request.POST
    code = str(payload.get("code", "")).strip().upper()
    try:
        bill_total = Decimal(str(payload.get("bill_total", "0")))
    except (InvalidOperation, TypeError):
        return JsonResponse({"valid": False, "message": "Enter a valid bill amount."}, status=400)
    coupon = Coupon.objects.filter(code=code).first()
    if coupon is None:
        return JsonResponse({"valid": False, "message": "Coupon not found."}, status=404)
    valid, result = coupon.validate_for_bill(bill_total)
    return JsonResponse({
        "valid": valid,
        "discount": str(result) if valid else "0.00",
        "message": "Coupon is valid." if valid else result,
    })
