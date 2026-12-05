"""Тесты регистрации и авторизации."""

from rest_framework import status
from rest_framework.test import APITestCase

from users.models import CustomUser

PASSWORD = "S3cureP@ssw0rd!"


class AuthTests(APITestCase):
    """Регистрация, получение и обновление JWT."""

    def setUp(self):
        self.payload = {
            "email": "new@example.com",
            "username": "newuser",
            "name": "Новый пользователь",
            "password": PASSWORD,
        }

    def test_register_creates_user_with_hashed_password(self):
        response = self.client.post(
            "/users/user/create/", self.payload, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        user = CustomUser.objects.get(email=self.payload["email"])
        self.assertTrue(user.check_password(PASSWORD))
        self.assertNotIn("password", response.data)

    def test_register_requires_password(self):
        payload = self.payload.copy()
        payload.pop("password")

        response = self.client.post(
            "/users/user/create/", payload, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("password", response.data)
        self.assertFalse(CustomUser.objects.exists())

    def test_login_and_refresh(self):
        CustomUser.objects.create_user(
            username="newuser",
            email=self.payload["email"],
            password=PASSWORD,
        )

        login_response = self.client.post(
            "/api/token/",
            {"email": self.payload["email"], "password": PASSWORD},
            format="json",
        )

        self.assertEqual(login_response.status_code, status.HTTP_200_OK)
        self.assertIn("access", login_response.data)
        self.assertIn("refresh", login_response.data)

        refresh_response = self.client.post(
            "/api/token/refresh/",
            {"refresh": login_response.data["refresh"]},
            format="json",
        )

        self.assertEqual(refresh_response.status_code, status.HTTP_200_OK)
        self.assertIn("access", refresh_response.data)

    def test_login_with_wrong_password(self):
        CustomUser.objects.create_user(
            username="newuser",
            email=self.payload["email"],
            password=PASSWORD,
        )

        response = self.client.post(
            "/api/token/",
            {"email": self.payload["email"], "password": "wrong-password"},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_authenticated_user_can_read_own_profile(self):
        user = CustomUser.objects.create_user(
            username="newuser",
            email=self.payload["email"],
            password=PASSWORD,
        )
        login_response = self.client.post(
            "/api/token/",
            {"email": self.payload["email"], "password": PASSWORD},
            format="json",
        )
        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {login_response.data['access']}"
        )

        response = self.client.get(f"/users/user/detail/{user.id}/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["email"], self.payload["email"])
