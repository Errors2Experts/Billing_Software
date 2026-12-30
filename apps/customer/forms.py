
from django import forms
from django.core.validators import RegexValidator
from django.core.exceptions import ValidationError

from .models import (
    Customer,
    Supplier,
    Offer,
    Coupon,
    LoyaltyRule,
)


class StyledModelForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name, field in self.fields.items():

            if isinstance(field.widget, forms.CheckboxInput):
                field.widget.attrs["class"] = "form-check-input"

            else:
                field.widget.attrs["class"] = "form-control"

            if name == "phone":

                field.max_length = 10
                field.min_length = 10

                field.validators.append(
                    RegexValidator(
                        regex=r"^[0-9]{10}$",
                        message="Enter exactly 10 digits."
                    )
                )

                field.help_text = (
                    "Enter exactly 10 digits. Example: 9876543210"
                )

                field.widget.attrs.update({
                    "maxlength": "10",
                    "minlength": "10",
                    "inputmode": "numeric",
                    "pattern": "[0-9]{10}",
                })

            if name == "email":

                field.help_text = (
                    "Enter a valid email address. "
                    "Example: name@gmail.com"
                )

                field.error_messages["invalid"] = (
                    "Enter a valid email address."
                )


class CustomerForm(StyledModelForm):

    class Meta:
        model = Customer

        fields = [
            "name",
            "phone",
            "address",
            "gstin",
            "customer_type",
            "is_active",
            "promotional_opt_in",
            "email_opt_in",
            "sms_opt_in",
            "whatsapp_opt_in",
        ]

    def clean_phone(self):

        value = (self.cleaned_data.get("phone") or "").strip()

        return value or None

    def clean_gstin(self):

        return (
            self.cleaned_data.get("gstin") or ""
        ).strip().upper()


class SupplierForm(StyledModelForm):

    class Meta:
        model = Supplier

        fields = [
            "name",
            "contact_person",
            "phone",
            "email",
            "address",
            "gstin",
            "opening_balance",
            "is_active",
        ]

    def clean_phone(self):

        return (
            self.cleaned_data.get("phone") or ""
        ).strip()

    def clean_gstin(self):

        return (
            self.cleaned_data.get("gstin") or ""
        ).strip().upper()


class OfferForm(StyledModelForm):

    class Meta:
        model = Offer

        fields = [
            "name",
            "description",
            "discount_type",
            "discount_value",
            "minimum_bill_value",
            "starts_at",
            "ends_at",
            "is_active",
            "product_ids",
            "category_ids",
        ]

        widgets = {
            "starts_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
            "ends_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
            "product_ids": forms.Textarea(
                attrs={
                    "rows": 2,
                    "placeholder": '["1", "2"]',
                }
            ),
            "category_ids": forms.Textarea(
                attrs={
                    "rows": 2,
                    "placeholder": '["3", "4"]',
                }
            ),
        }

    def clean(self):

        cleaned = super().clean()

        start = cleaned.get("starts_at")
        end = cleaned.get("ends_at")
        discount_type = cleaned.get("discount_type")
        discount_value = cleaned.get("discount_value")

        if start and end and end <= start:
            self.add_error(
                "ends_at",
                "End date must be later than start date.",
            )

        if (
            discount_type == Offer.DiscountType.PERCENT
            and discount_value is not None
            and discount_value > 100
        ):
            self.add_error(
                "discount_value",
                "Percentage discount cannot exceed 100.",
            )

        return cleaned


class CouponForm(StyledModelForm):

    class Meta:
        model = Coupon

        fields = [
            "code",
            "discount_type",
            "discount_value",
            "minimum_bill_value",
            "starts_at",
            "ends_at",
            "usage_limit",
            "is_active",
        ]

        widgets = {
            "starts_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
            "ends_at": forms.DateTimeInput(
                attrs={"type": "datetime-local"},
                format="%Y-%m-%dT%H:%M",
            ),
        }

    def clean_code(self):

        return self.cleaned_data["code"].strip().upper()

    def clean(self):

        cleaned = super().clean()

        start = cleaned.get("starts_at")
        end = cleaned.get("ends_at")

        if start and end and end <= start:
            self.add_error(
                "ends_at",
                "Coupon end date must be later than start date.",
            )

        if (
            cleaned.get("discount_type") == Coupon.DiscountType.PERCENT
            and cleaned.get("discount_value") is not None
            and cleaned.get("discount_value") > 100
        ):
            self.add_error(
                "discount_value",
                "Percentage discount cannot exceed 100.",
            )

        return cleaned


class LoyaltyRuleForm(StyledModelForm):

    class Meta:
        model = LoyaltyRule

        fields = [
            "name",
            "spend_amount",
            "points_per_spend",
            "redemption_value_per_point",
            "expiry_days",
            "is_active",
        ]
