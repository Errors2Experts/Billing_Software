
from django.test import TestCase
from django.urls import reverse

from .models import User
from .roles import Role


class LoginDashboardTests(TestCase):

    def setUp(self):
        self.user = User.objects.create_user(
            username="testuser",
            email="test@example.com",
            password="Test@12345"
        )

    def test_login_page_loads(self):
        response = self.client.get(
            reverse("user_admin:login")
        )

        self.assertEqual(response.status_code, 200)

    def test_valid_login_redirects_to_dashboard(self):
        response = self.client.post(
            reverse("user_admin:login"),
            {
                "username": "testuser",
                "password": "Test@12345",
            }
        )

        self.assertRedirects(
            response,
            reverse("user_admin:dashboard"),
            fetch_redirect_response=False
        )

    def test_dashboard_requires_login(self):
        response = self.client.get(
            reverse("user_admin:dashboard")
        )

        self.assertEqual(response.status_code, 302)
        self.assertIn(
            reverse("user_admin:login"),
            response.url
        )

    def test_authenticated_user_can_open_dashboard(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("user_admin:dashboard")
        )

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(
            response,
            "user_admin/dashboard.html"
        )

    def test_dashboard_displays_user_role(self):
        self.client.force_login(self.user)

        response = self.client.get(
            reverse("user_admin:dashboard")
        )

        self.assertEqual(
            response.context["user_role"],
            "No role assigned"
        )

    def test_logout_redirects_to_login(self):
        self.client.force_login(self.user)

        response = self.client.post(
            reverse("user_admin:logout")
        )

        self.assertRedirects(
            response,
            reverse("user_admin:login"),
            fetch_redirect_response=False
        )
