
from decimal import Decimal

from django.contrib.auth.models import AnonymousUser, Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.http import HttpResponse
from django.test import RequestFactory, TestCase
from django.urls import reverse
from django.views import View

from .models import RolePolicy, User, UserPreference
from .permissions import RoleRequiredMixin, role_required
from .roles import Role


# Common helper function
def make_user(username, role=None):
    user = User.objects.create_user(
        username,
        f"{username}@shop.com",
        "Pass@1234"
    )

    if role:
        user.groups.add(Group.objects.get(name=role))

    return user


class UserModelTests(TestCase):

    def test_str_prefers_full_name_then_username(self):
        self.assertEqual(
            str(User(username="meena", first_name="Meena", last_name="K")),
            "Meena K"
        )
        self.assertEqual(str(User(username="meena")), "meena")

    def test_blank_phone_is_stored_as_null(self):
        first = User.objects.create_user(
            "u1", "u1@shop.com", "Pass@1234", phone=""
        )
        second = User.objects.create_user(
            "u2", "u2@shop.com", "Pass@1234", phone=""
        )

        self.assertIsNone(first.phone)
        self.assertIsNone(second.phone)

    def test_email_must_be_unique(self):
        User.objects.create_user("u1", "same@shop.com", "Pass@1234")

        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user("u2", "same@shop.com", "Pass@1234")

    def test_phone_must_be_unique(self):
        User.objects.create_user(
            "u1", "u1@shop.com", "Pass@1234", phone="9876543210"
        )

        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user(
                "u2", "u2@shop.com", "Pass@1234", phone="9876543210"
            )


class UserPreferenceTests(TestCase):

    def test_new_user_gets_default_preference(self):
        user = User.objects.create_user("u1", "u1@shop.com", "Pass@1234")

        self.assertEqual(
            user.preference.language,
            UserPreference.Language.ENGLISH
        )
        self.assertEqual(
            user.preference.theme,
            UserPreference.Theme.LIGHT
        )

    def test_saving_existing_user_does_not_create_second_preference(self):
        user = User.objects.create_user("u1", "u1@shop.com", "Pass@1234")
        user.first_name = "Meena"
        user.save()

        self.assertEqual(
            UserPreference.objects.filter(user=user).count(),
            1
        )

    def test_language_values_match_django_language_codes(self):
        self.assertEqual(UserPreference.Language.values, ["en", "ta"])


class UserAdminTests(TestCase):

    def setUp(self):
        admin_user = User.objects.create_superuser(
            "boss", "boss@shop.com", "Pass@1234"
        )
        self.client.force_login(admin_user)

    def test_admin_pages_load(self):
        pages = (
            "admin:user_admin_user_changelist",
            "admin:user_admin_user_add",
            "admin:user_admin_userpreference_changelist",
            "admin:user_admin_rolepolicy_changelist",
        )

        for page in pages:
            with self.subTest(page=page):
                self.assertEqual(
                    self.client.get(reverse(page)).status_code,
                    200
                )


class RoleResolutionTests(TestCase):

    def test_superuser_is_admin(self):
        user = User.objects.create_superuser(
            "boss", "boss@shop.com", "Pass@1234"
        )
        self.assertEqual(user.role, Role.ADMIN)

    def test_user_without_group_has_no_role(self):
        self.assertIsNone(make_user("nobody").role)

    def test_role_comes_from_group(self):
        self.assertEqual(make_user("meena", Role.CASHIER).role, Role.CASHIER)

    def test_highest_privilege_wins_when_user_has_two_roles(self):
        user = make_user("meena", Role.CASHIER)
        user.groups.add(Group.objects.get(name=Role.ACCOUNTANT))

        self.assertEqual(user.role, Role.ACCOUNTANT)

    def test_groups_that_are_not_roles_are_ignored(self):
        user = make_user("meena")
        user.groups.add(Group.objects.create(name="Interns"))

        self.assertIsNone(user.role)

    def test_role_is_looked_up_once_per_user_instance(self):
        user = make_user("meena", Role.CASHIER)

        with self.assertNumQueries(1):
            self.assertEqual(user.role, user.role)


class DiscountLimitTests(TestCase):

    def set_limit(self, role, percent):
        RolePolicy.objects.filter(group__name=role).update(
            max_discount_percent=Decimal(percent)
        )

    def test_admin_has_no_limit(self):
        admin = make_user("admin1", Role.ADMIN)

        self.assertIsNone(admin.max_discount_percent)
        self.assertTrue(admin.can_give_discount(100))

    def test_limited_role_can_give_discount_up_to_its_limit(self):
        self.set_limit(Role.CASHIER, "5")
        cashier = make_user("cashier1", Role.CASHIER)

        self.assertTrue(cashier.can_give_discount(5))
        self.assertTrue(cashier.can_give_discount("4.99"))
        self.assertFalse(cashier.can_give_discount("5.01"))

    def test_roles_have_separate_limits(self):
        self.set_limit(Role.ACCOUNTANT, "10")
        self.set_limit(Role.CASHIER, "5")

        accountant = make_user("acc1", Role.ACCOUNTANT)
        cashier = make_user("cashier1", Role.CASHIER)

        self.assertEqual(accountant.max_discount_percent, Decimal("10"))
        self.assertEqual(cashier.max_discount_percent, Decimal("5"))

    def test_default_limit_is_zero_until_admin_sets_one(self):
        cashier = make_user("cashier1", Role.CASHIER)

        self.assertEqual(cashier.max_discount_percent, Decimal("0"))
        self.assertFalse(cashier.can_give_discount("0.01"))

    def test_user_without_role_cannot_give_discount(self):
        self.assertFalse(make_user("nobody").can_give_discount("0.01"))

    def test_missing_policy_row_means_zero(self):
        RolePolicy.objects.filter(group__name=Role.CASHIER).delete()
        cashier = make_user("cashier1", Role.CASHIER)

        self.assertEqual(cashier.max_discount_percent, Decimal("0"))


class RolePolicyTests(TestCase):

   def test_migration_creates_the_three_roles(self):
    names = Group.objects.filter(
        name__in=Role.All
    ).values_list("name", flat=True)

    self.assertCountEqual(names, Role.All)

    def test_only_limited_roles_get_a_policy(self):
        names = RolePolicy.objects.values_list(
            "group__name", flat=True
        )

        self.assertCountEqual(
            names,
            [Role.ACCOUNTANT, Role.CASHIER]
        )

    def test_form_validation_rejects_limit_outside_0_to_100(self):
        policy = RolePolicy.objects.get(group__name=Role.CASHIER)

        for value in ("-1", "100.01"):
            with self.subTest(value=value):
                policy.max_discount_percent = Decimal(value)

                with self.assertRaises(ValidationError):
                    policy.full_clean()

    def test_database_rejects_limit_outside_0_to_100(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            RolePolicy.objects.filter(
                group__name=Role.CASHIER
            ).update(max_discount_percent=Decimal("101"))


class RoleRequiredTests(TestCase):

    def setUp(self):
        @role_required(Role.ADMIN, Role.ACCOUNTANT)
        def sample_view(request):
            return HttpResponse("ok")

        self.view = sample_view

    def call(self, user):
        request = RequestFactory().get("/")
        request.user = user

        return self.view(request)

    def test_allowed_roles_get_the_page(self):
        for role in (Role.ADMIN, Role.ACCOUNTANT):
            with self.subTest(role=role):
                response = self.call(
                    make_user(f"user_{role}", role)
                )
                self.assertEqual(response.status_code, 200)

    def test_other_roles_get_403(self):
        with self.assertRaises(PermissionDenied):
            self.call(make_user("cashier1", Role.CASHIER))

    def test_user_without_role_gets_403(self):
        with self.assertRaises(PermissionDenied):
            self.call(make_user("nobody"))

    def test_anonymous_user_is_sent_to_login(self):
        self.assertEqual(
            self.call(AnonymousUser()).status_code,
            302
        )


class RoleRequiredMixinTests(TestCase):

    class AdminOnlyView(RoleRequiredMixin, View):
        allowed_roles = (Role.ADMIN,)

        def get(self, request):
            return HttpResponse("ok")

    def call(self, user):
        request = RequestFactory().get("/")
        request.user = user

        return self.AdminOnlyView.as_view()(request)

    def test_allowed_role_gets_the_page(self):
        self.assertEqual(
            self.call(make_user("admin1", Role.ADMIN)).status_code,
            200
        )

    def test_other_role_gets_403(self):
        with self.assertRaises(PermissionDenied):
            self.call(make_user("cashier1", Role.CASHIER))

    def test_anonymous_user_is_sent_to_login(self):
        self.assertEqual(
            self.call(AnonymousUser()).status_code,
            302
        )
