from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db.migrations.loader import MigrationLoader
from django.test import SimpleTestCase
from django.urls import reverse
from PIL import Image, ImageChops

from common.testing import ApplicationTestCase

from .avatars import initial_avatar
from .managers import UserManager

User = get_user_model()


class AvatarTests(SimpleTestCase):
    def test_letters_are_centered_and_inside_different_sizes(self):
        for size in (64, 100, 256, 512):
            for name in (
                "Анна",
                "Дмитрий",
                "Йона",
                "Жанна",
                "William",
                "ß",
                "",
            ):
                with self.subTest(size=size, name=name):
                    avatar = initial_avatar(name, size=size)
                    with Image.open(avatar) as image:
                        self.assertEqual(image.size, (size, size))
                        self.assertEqual(image.format, "PNG")
                        background = Image.new(
                            image.mode, image.size, image.getpixel((0, 0))
                        )
                        bounds = ImageChops.difference(
                            image, background
                        ).getbbox()
                        self.assertIsNotNone(bounds)
                        left, top, right, bottom = bounds
                        self.assertGreater(left, 0)
                        self.assertGreater(top, 0)
                        self.assertLess(right, size)
                        self.assertLess(bottom, size)
                        self.assertLessEqual(abs(left - (size - right)), 3)
                        self.assertLessEqual(abs(top - (size - bottom)), 3)

    def test_default_size_can_be_changed_in_one_constant(self):
        with patch("users.avatars.AVATAR_SIZE", 100):
            with Image.open(initial_avatar("Анна")) as image:
                self.assertEqual(image.size, (100, 100))

    def test_invalid_avatar_sizes(self):
        for size in (0, -1, 1.5, "100"):
            with self.subTest(size=size), self.assertRaises(ValueError):
                initial_avatar("Анна", size=size)


class UserFormReviewTests(ApplicationTestCase):
    def test_guest_get_forms_are_unbound_and_create_nothing(self):
        count = User.objects.count()
        for route in ("users:register", "users:login"):
            response = self.client.get(
                reverse(route),
                {"email": "new@example.com", "password": "Forest!31415"},
            )
            self.assertEqual(response.status_code, 200)
            self.assertFalse(response.context["form"].is_bound)
            self.assertFalse(response.context["form"].errors)
            self.assertEqual(User.objects.count(), count)

    def test_guest_empty_post_forms_show_required_errors(self):
        count = User.objects.count()
        for route in ("users:register", "users:login"):
            response = self.client.post(reverse(route), {})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["form"].is_bound)
            self.assertIn("email", response.context["form"].errors)
            self.assertIn("password", response.context["form"].errors)
            self.assertEqual(User.objects.count(), count)

    def test_profile_and_password_get_do_not_modify_user(self):
        self.client.force_login(self.owner)
        before = User.objects.values().get(pk=self.owner.pk)
        for route in ("users:edit_profile", "users:change_password"):
            response = self.client.get(
                reverse(route), {"name": "Подмена", "email": "new@example.com"}
            )
            self.assertEqual(response.status_code, 200)
            self.assertFalse(response.context["form"].is_bound)
            self.assertFalse(response.context["form"].errors)
            self.assertEqual(
                User.objects.values().get(pk=self.owner.pk), before
            )

    def test_profile_and_password_empty_post_show_errors(self):
        self.client.force_login(self.owner)
        before = User.objects.values().get(pk=self.owner.pk)
        for route in ("users:edit_profile", "users:change_password"):
            response = self.client.post(reverse(route), {})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["form"].is_bound)
            self.assertTrue(response.context["form"].errors)
            self.assertEqual(
                User.objects.values().get(pk=self.owner.pk), before
            )

    def test_manager_and_initial_migration_remain_compatible(self):
        self.assertIsInstance(User.objects, UserManager)
        migration = MigrationLoader(None).disk_migrations[
            ("users", "0001_initial")
        ]
        user_model = next(
            operation
            for operation in migration.operations
            if getattr(operation, "name", None) == "User"
        )
        self.assertIsInstance(
            dict(user_model.managers)["objects"], UserManager
        )
