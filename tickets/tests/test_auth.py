from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

User = get_user_model()


class AuthTests(APITestCase):
    def test_register_creates_customer(self):
        url = reverse("auth-register")
        payload = {"email": "new@example.com", "password": "secretpass123"}
        response = self.client.post(url, payload, format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(response.data["email"], payload["email"])
        self.assertEqual(response.data["role"], User.Roles.CUSTOMER)
        self.assertTrue(User.objects.filter(email=payload["email"]).exists())

    def test_login_returns_tokens(self):
        user = User.objects.create_user(email="login@example.com", password="secretpass123")
        url = reverse("auth-login")
        response = self.client.post(
            url, {"email": "login@example.com", "password": "secretpass123"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn("access", response.data)
        self.assertIn("refresh", response.data)

    def test_me_returns_profile(self):
        user = User.objects.create_user(email="me@example.com", password="secretpass123")
        url = reverse("auth-me")
        self.client.force_authenticate(user=user)
        response = self.client.get(url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], user.email)
        self.assertEqual(response.data["role"], user.role)
