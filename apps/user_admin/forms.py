
from django import forms
from django.contrib.auth import authenticate
from django.contrib.auth.forms import (
    AuthenticationForm,
    UserCreationForm,
    SetPasswordForm,
)
from django.contrib.auth.models import Group
from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from django.db.models import Q

from .models import (
    User,
    ShopProfile,
    InvoiceSettings,
    UserPreference,
)


class StyledForm(forms.ModelForm):

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)

        for name, field in self.fields.items():

            if isinstance(field.widget, forms.CheckboxInput):
                continue

            css_class = (
                "form-select"
                if isinstance(field.widget, forms.Select)
                else "form-control"
            )

            existing_class = field.widget.attrs.get("class", "")
            field.widget.attrs["class"] = (
                f"{existing_class} {css_class}".strip()
            )

            # Phone number validation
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

            # Email validation message
            if name == "email":
                field.help_text = (
                    "Enter a valid email address. "
                    "Example: name@gmail.com"
                )

                field.error_messages["invalid"] = (
                    "Enter a valid email address."
                )


class LoginForm(AuthenticationForm):

    username = forms.CharField(
        label="Username or email",
        widget=forms.TextInput(
            attrs={
                "autofocus": True,
                "class": "form-control",
            }
        ),
    )

    password = forms.CharField(
        widget=forms.PasswordInput(
            attrs={"class": "form-control"}
        ),
    )

    def clean(self):

        cleaned_data = self.cleaned_data

        identifier = cleaned_data.get("username")
        password = cleaned_data.get("password")

        if not identifier or not password:
            return cleaned_data

        user = User.objects.filter(
            Q(username__iexact=identifier)
            | Q(email__iexact=identifier)
        ).first()

        if user and user.is_locked():
            raise ValidationError(
                "Account temporarily locked. Try again after 15 minutes."
            )

        username = user.username if user else identifier

        self.user_cache = authenticate(
            self.request,
            username=username,
            password=password,
        )

        if self.user_cache is None:

            if user:
                user.register_failed_login()

            raise ValidationError(
                "Invalid username/email or password."
            )

        self.confirm_login_allowed(self.user_cache)
        self.user_cache.reset_login_failures()

        return cleaned_data


class UserCreateForm(StyledForm, UserCreationForm):

    role = forms.ChoiceField(
        choices=[
            (role, role)
            for role in ("Admin", "Accountant", "Cashier")
        ]
    )

    class Meta(UserCreationForm.Meta):

        model = User

        fields = (
            "username",
            "first_name",
            "last_name",
            "email",
            "phone",
            "is_active",
        )

    def clean_email(self):

        email = self.cleaned_data["email"].strip().lower()

        if User.objects.filter(email__iexact=email).exists():
            raise ValidationError("Email already exists.")

        return email

    def save(self, commit=True):

        user = super().save(commit=commit)

        if commit:

            group, _ = Group.objects.get_or_create(
                name=self.cleaned_data["role"]
            )

            user.groups.set([group])

        return user


class UserUpdateForm(StyledForm):

    role = forms.ChoiceField(
        choices=[
            (role, role)
            for role in ("Admin", "Accountant", "Cashier")
        ]
    )

    class Meta:

        model = User

        fields = (
            "first_name",
            "last_name",
            "email",
            "phone",
            "is_active",
        )

    def __init__(self, *args, **kwargs):

        super().__init__(*args, **kwargs)

        # Get role from Django Groups
        self.fields["role"].initial = (
            self.instance.groups.filter(
                name__in=("Admin", "Accountant", "Cashier")
            )
            .values_list("name", flat=True)
            .first()
            or "Cashier"
        )

    def clean_email(self):

        email = self.cleaned_data["email"].strip().lower()

        if User.objects.filter(
            email__iexact=email
        ).exclude(pk=self.instance.pk).exists():

            raise ValidationError("Email already exists.")

        return email

    def save(self, commit=True):

        user = super().save(commit=commit)

        if commit:

            group, _ = Group.objects.get_or_create(
                name=self.cleaned_data["role"]
            )

            user.groups.set([group])

        return user


class ShopProfileForm(StyledForm):

    class Meta:

        model = ShopProfile

        fields = (
            "business_name",
            "address",
            "gstin",
            "logo",
            "upi_id",
            "bank_name",
            "bank_account_name",
            "bank_account_number",
            "ifsc_code",
        )

    def clean_gstin(self):

        gstin = self.cleaned_data.get(
            "gstin", ""
        ).strip().upper()

        if gstin:

            import re

            pattern = (
                r"^[0-9]{2}[A-Z]{5}[0-9]{4}"
                r"[A-Z][1-9A-Z]Z[0-9A-Z]$"
            )

            if not re.fullmatch(pattern, gstin):
                raise ValidationError(
                    "Enter a valid 15-character GSTIN."
                )

        return gstin


class InvoiceSettingsForm(StyledForm):

    class Meta:

        model = InvoiceSettings

        fields = (
            "invoice_prefix",
            "next_number",
            "default_tax_percent",
            "terms",
            "footer_text",
        )


class PreferenceForm(StyledForm):

    class Meta:

        model = UserPreference

        fields = (
            "language",
            "theme",
        )


class PasswordResetRequestForm(forms.Form):

    email = forms.EmailField(
        label="Email address",
        widget=forms.EmailInput(
            attrs={
                "class": "form-control",
                "placeholder": "Enter registered email",
            }
        ),
    )


class OTPVerificationForm(forms.Form):

    otp = forms.RegexField(
        regex=r"^[0-9]{6}$",
        min_length=6,
        max_length=6,
        label="Enter OTP",
        error_messages={
            "invalid": "Enter a valid 6-digit OTP.",
        },
        widget=forms.TextInput(
            attrs={
                "class": "form-control",
                "placeholder": "Enter 6-digit OTP",
                "inputmode": "numeric",
                "autocomplete": "one-time-code",
            }
        ),
    )


class NewPasswordForm(SetPasswordForm):

    def __init__(self, user, *args, **kwargs):

        super().__init__(user, *args, **kwargs)

        for field in self.fields.values():
            field.widget.attrs["class"] = "form-control"
