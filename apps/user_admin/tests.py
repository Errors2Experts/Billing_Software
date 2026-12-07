from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from .models import User, UserPreference


class UserModelTests(TestCase):
    def test_str_prefers_full_name_then_username(self):
        self.assertEqual(str(User(username="meena", first_name="Meena", last_name="K")), "Meena K")
        self.assertEqual(str(User(username="meena")), "meena")

    def test_blank_phone_is_stored_as_null(self):
        first = User.objects.create_user("u1", "u1@shop.com", "Pass@1234", phone="")
        second = User.objects.create_user("u2", "u2@shop.com", "Pass@1234", phone="")
        self.assertIsNone(first.phone)
        self.assertIsNone(second.phone)

    def test_email_must_be_unique(self):
        User.objects.create_user("u1", "same@shop.com", "Pass@1234")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user("u2", "same@shop.com", "Pass@1234")

    def test_phone_must_be_unique(self):
        User.objects.create_user("u1", "u1@shop.com", "Pass@1234", phone="9876543210")
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.create_user("u2", "u2@shop.com", "Pass@1234", phone="9876543210")


class UserPreferenceTests(TestCase):
    def test_new_user_gets_default_preference(self):
        user = User.objects.create_user("u1", "u1@shop.com", "Pass@1234")
        self.assertEqual(user.preference.language, UserPreference.Language.ENGLISH)
        self.assertEqual(user.preference.theme, UserPreference.Theme.LIGHT)

    def test_saving_existing_user_does_not_create_second_preference(self):
        user = User.objects.create_user("u1", "u1@shop.com", "Pass@1234")
        user.first_name = "Meena"
        user.save()
        self.assertEqual(UserPreference.objects.filter(user=user).count(), 1)

    def test_language_values_match_django_language_codes(self):
        self.assertEqual(UserPreference.Language.values, ["en", "ta"])


class UserAdminTests(TestCase):
    def setUp(self):
        admin_user = User.objects.create_superuser("boss", "boss@shop.com", "Pass@1234")
        self.client.force_login(admin_user)

    def test_admin_pages_load(self):
        pages = (
            "admin:user_admin_user_changelist",
            "admin:user_admin_user_add",
            "admin:user_admin_userpreference_changelist",
        )
        for page in pages:
            with self.subTest(page=page):
                self.assertEqual(self.client.get(reverse(page)).status_code, 200)