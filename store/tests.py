"""Тесты каталога и корзины."""

from decimal import Decimal

from rest_framework import status
from rest_framework.test import APITestCase

from store.models import Cart, CartProduct, Product
from users.models import CustomUser

PASSWORD = "S3cureP@ssw0rd!"


def create_user(email="user@example.com", username="user", **extra):
    """Создаёт тестового пользователя."""

    return CustomUser.objects.create_user(
        username=username,
        email=email,
        password=PASSWORD,
        **extra,
    )


class CatalogPermissionTests(APITestCase):
    """Запись в каталог разрешена только администраторам."""

    def setUp(self):
        self.user = create_user()
        self.admin = create_user(
            email="admin@example.com",
            username="admin",
            is_staff=True,
        )
        self.payload = {"name": "Тестовый товар", "price": "10.00"}

    def test_anonymous_cannot_create_product(self):
        response = self.client.post(
            "/store/product/create/", self.payload, format="json"
        )

        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )
        self.assertFalse(Product.objects.exists())

    def test_regular_user_cannot_create_product(self):
        self.client.force_authenticate(self.user)

        response = self.client.post(
            "/store/product/create/", self.payload, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertFalse(Product.objects.exists())

    def test_admin_can_create_product(self):
        self.client.force_authenticate(self.admin)

        response = self.client.post(
            "/store/product/create/", self.payload, format="json"
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertTrue(
            Product.objects.filter(name=self.payload["name"]).exists()
        )

    def test_anonymous_can_read_products(self):
        Product.objects.create(name="Товар", price=Decimal("5.00"))

        response = self.client.get("/store/product/list/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)


class CartTests(APITestCase):
    """Основные операции с корзиной."""

    def setUp(self):
        self.user = create_user()
        self.other = create_user(email="other@example.com", username="other")
        self.product = Product.objects.create(
            name="Молоко",
            price=Decimal("99.90"),
        )
        self.client.force_authenticate(self.user)

    def add_to_cart(self, quantity=1):
        """Добавляет товар в корзину текущего пользователя."""

        return self.client.post(
            "/store/cart/add/",
            {"product": self.product.id, "quantity": quantity},
            format="json",
        )

    def test_add_uses_requested_quantity(self):
        response = self.add_to_cart(quantity=5)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        item = CartProduct.objects.get(product=self.product)
        self.assertEqual(item.quantity, 5)

    def test_repeated_add_increments_quantity(self):
        self.add_to_cart(quantity=3)
        self.add_to_cart(quantity=2)

        self.assertEqual(CartProduct.objects.count(), 1)
        self.assertEqual(CartProduct.objects.get().quantity, 5)

    def test_cart_info_returns_totals(self):
        self.add_to_cart(quantity=2)

        response = self.client.get("/store/cart/info/")

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data["total_items"], 2)
        self.assertEqual(
            Decimal(str(response.data["total_price"])),
            Decimal("199.80"),
        )

    def test_update_item_quantity(self):
        self.add_to_cart(quantity=1)
        item = CartProduct.objects.get()

        response = self.client.patch(
            f"/store/cart/update/{item.id}/",
            {"quantity": 4},
            format="json",
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        item.refresh_from_db()
        self.assertEqual(item.quantity, 4)

    def test_remove_item(self):
        self.add_to_cart(quantity=1)
        item = CartProduct.objects.get()

        response = self.client.delete(f"/store/cart/remove/{item.id}/")

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(CartProduct.objects.filter(pk=item.pk).exists())

    def test_clear_cart(self):
        self.add_to_cart(quantity=1)

        response = self.client.delete("/store/cart/clear/")

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(CartProduct.objects.count(), 0)

    def test_user_cannot_change_other_user_cart(self):
        self.add_to_cart(quantity=1)
        item = CartProduct.objects.get()
        self.client.force_authenticate(self.other)

        update_response = self.client.patch(
            f"/store/cart/update/{item.id}/",
            {"quantity": 9},
            format="json",
        )
        remove_response = self.client.delete(
            f"/store/cart/remove/{item.id}/"
        )

        self.assertEqual(update_response.status_code, status.HTTP_404_NOT_FOUND)
        self.assertEqual(remove_response.status_code, status.HTTP_404_NOT_FOUND)
        item.refresh_from_db()
        self.assertEqual(item.quantity, 1)

    def test_anonymous_cannot_use_cart(self):
        self.client.force_authenticate(None)

        response = self.client.get("/store/cart/info/")

        self.assertIn(
            response.status_code,
            (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
        )


class UserDeletionTests(APITestCase):
    """Удаление пользователя не должно падать из-за корзины."""

    def test_delete_user_with_cart_cascades(self):
        user = create_user()
        product = Product.objects.create(name="Сыр", price=Decimal("100.00"))
        self.client.force_authenticate(user)
        self.client.post(
            "/store/cart/add/",
            {"product": product.id, "quantity": 2},
            format="json",
        )
        self.assertTrue(Cart.objects.filter(owner=user).exists())
        self.assertTrue(CartProduct.objects.exists())

        response = self.client.delete(f"/users/user/delete/{user.id}/")

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(CustomUser.objects.filter(pk=user.pk).exists())
        self.assertFalse(Cart.objects.exists())
        self.assertFalse(CartProduct.objects.exists())
