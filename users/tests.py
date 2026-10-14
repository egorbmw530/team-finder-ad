from io import BytesIO, StringIO
from unittest.mock import patch

from django.contrib.auth import SESSION_KEY
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.urls import reverse
from PIL import Image

from common.testing import ApplicationTestCase
from projects.models import Project

from .forms import ProfileForm, RegistrationForm
from .models import User


class UserTests(ApplicationTestCase):
    def test_user_manager_and_avatar(self):
        self.assertEqual(self.owner.USERNAME_FIELD, "email")
        self.assertTrue(self.owner.check_password("Route!31415"))
        self.assertNotEqual(self.owner.password, "Route!31415")
        with (
            self.owner.avatar.open("rb") as stream,
            Image.open(stream) as image,
        ):
            self.assertEqual(image.size, (256, 256))
            self.assertEqual(image.format, "PNG")
            self.assertGreater(len(image.getcolors(maxcolors=65536)), 1)
        with self.assertRaises(ValueError):
            User.objects.create_user(
                email="", password="secret", name="A", surname="B"
            )

    def test_manager_requires_name_and_surname(self):
        with self.assertRaises(ValidationError):
            User.objects.create_user(
                email="invalid@example.com", password="Route!31415"
            )

    def test_email_database_uniqueness_ignores_case(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            User.objects.filter(pk=self.other.pk).update(
                email="OWNER@example.com"
            )

    def test_superuser_manager(self):
        user = User.objects.create_superuser(
            "ADMIN@example.com",
            "Route!31415",
            name="Админ",
            surname="Сайта",
        )
        self.assertEqual(user.email, "admin@example.com")
        self.assertTrue(user.is_staff and user.is_superuser)
        with self.assertRaises(ValueError):
            User.objects.create_superuser(
                "bad@example.com", "secret", is_staff=False
            )

    def test_registration_redirects_to_login(self):
        response = self.client.post(
            reverse("users:register"),
            {
                "name": "Ирина",
                "surname": "Лебедева",
                "email": "IRINA@example.com",
                "password": "Forest!31415",
            },
        )
        self.assertRedirects(response, reverse("users:login"))
        self.assertNotIn(SESSION_KEY, self.client.session)
        self.assertTrue(User.objects.get(email="irina@example.com").avatar)

    def test_registration_rejects_empty_fields_and_weak_password(self):
        empty = RegistrationForm(
            data={"name": "", "surname": "", "email": "", "password": ""}
        )
        self.assertFalse(empty.is_valid())
        self.assertEqual(
            set(empty.errors), {"name", "surname", "email", "password"}
        )
        weak = RegistrationForm(
            data={
                "name": "Ирина",
                "surname": "Лебедева",
                "email": "irina@example.com",
                "password": "123",
            }
        )
        self.assertFalse(weak.is_valid())

    def test_registration_rejects_duplicate_email_and_long_name(self):
        data = {
            "name": "А" * 125,
            "surname": "Иванова",
            "email": "OWNER@example.com",
            "password": "Forest!31415",
        }
        form = RegistrationForm(data=data)
        self.assertFalse(form.is_valid())
        self.assertIn("name", form.errors)
        self.assertIn("email", form.errors)

    def test_login_case_insensitive_email(self):
        response = self.client.post(
            reverse("users:login"),
            {
                "email": "OWNER@example.com",
                "password": "Route!31415",
            },
        )
        self.assertRedirects(response, reverse("projects:list"))
        self.assertEqual(int(self.client.session[SESSION_KEY]), self.owner.pk)

    def test_login_wrong_password_and_inactive_account(self):
        for password in ("wrong", "Route!31415"):
            if password == "Route!31415":
                self.owner.is_active = False
                self.owner.save(update_fields=["is_active"])
            response = self.client.post(
                reverse("users:login"),
                {
                    "email": self.owner.email,
                    "password": password,
                },
            )
            self.assertContains(response, "Неверный email или пароль")
            self.assertNotIn(SESSION_KEY, self.client.session)

    def test_login_next_cannot_redirect_to_external_host(self):
        response = self.client.post(
            reverse("users:login"),
            {
                "email": self.owner.email,
                "password": "Route!31415",
                "next": "//evil.example/",
            },
        )
        self.assertRedirects(response, reverse("projects:list"))

    def test_login_next_returns_to_requested_page(self):
        response = self.client.post(
            reverse("users:login"),
            {
                "email": self.owner.email,
                "password": "Route!31415",
                "next": reverse("projects:favorites"),
            },
        )
        self.assertRedirects(response, reverse("projects:favorites"))

    def test_logout(self):
        self.client.force_login(self.owner)
        self.assertRedirects(
            self.client.get(reverse("users:logout")), reverse("projects:list")
        )
        self.assertNotIn(SESSION_KEY, self.client.session)

    def test_private_pages_redirect_guest(self):
        for route in ("users:edit_profile", "users:change_password"):
            url = reverse(route)
            self.assertRedirects(
                self.client.get(url), reverse("users:login") + "?next=" + url
            )

    def test_profile_public_and_navigation_uses_current_user(self):
        self.client.force_login(self.member)
        response = self.client.get(
            reverse("users:detail", args=[self.owner.pk])
        )
        self.assertContains(response, self.owner.email)
        self.assertContains(response, f'data-url="/users/{self.owner.pk}"')
        self.assertContains(response, f'href="/users/{self.member.pk}/"')
        self.assertContains(response, self.project.name)
        self.assertNotContains(response, "Добавить проект")

    def test_profile_edit_is_prefilled_and_only_updates_current_user(self):
        self.client.force_login(self.owner)
        response = self.client.get(reverse("users:edit_profile"))
        self.assertEqual(
            response.context["form"].initial["name"], self.owner.name
        )
        response = self.client.post(
            reverse("users:edit_profile"),
            self.profile_data(
                name="Новое имя",
                email="NEW@example.com",
                about="Разработчик",
                user_id=self.member.pk,
                is_staff="on",
            ),
        )
        self.assertRedirects(
            response, reverse("users:detail", args=[self.owner.pk])
        )
        self.owner.refresh_from_db()
        self.member.refresh_from_db()
        self.assertEqual(self.owner.email, "new@example.com")
        self.assertFalse(self.owner.is_staff)
        self.assertEqual(self.member.name, "Максим")

    def test_phone_normalization_and_duplicate_forms(self):
        self.owner.phone = "89001234567"
        self.owner.save()
        self.assertEqual(self.owner.phone, "+79001234567")
        for phone in ("89001234567", "+79001234567"):
            form = ProfileForm(
                self.profile_data(
                    email=self.member.email,
                    phone=phone,
                ),
                instance=self.member,
            )
            self.assertFalse(form.is_valid())
            self.assertIn("phone", form.errors)

    def test_phone_validation_and_optional_empty_value(self):
        for phone in (
            "123",
            "+780012345678",
            "79001234567",
            "8abcdefghij",
            "+7 9001234567",
        ):
            form = ProfileForm(
                self.profile_data(phone=phone), instance=self.owner
            )
            self.assertFalse(form.is_valid(), phone)
        form = ProfileForm(self.profile_data(phone=""), instance=self.owner)
        self.assertTrue(form.is_valid(), form.errors)
        self.assertIsNone(form.save().phone)

    def test_phone_database_uniqueness(self):
        self.owner.phone = "89001234567"
        self.owner.save()
        self.member.phone = "+79001234567"
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.member.save()

    def test_profile_email_and_about_validation(self):
        form = ProfileForm(
            self.profile_data(email="MEMBER@example.com", about="А" * 257),
            instance=self.owner,
        )
        self.assertFalse(form.is_valid())
        self.assertIn("email", form.errors)
        self.assertIn("about", form.errors)

    def test_profile_avatar_upload_and_invalid_file(self):
        buffer = BytesIO()
        Image.new("RGB", (32, 32), "blue").save(buffer, "PNG")
        uploaded = SimpleUploadedFile(
            "portrait.png", buffer.getvalue(), content_type="image/png"
        )
        form = ProfileForm(
            self.profile_data(), {"avatar": uploaded}, instance=self.owner
        )
        self.assertTrue(form.is_valid(), form.errors)
        user = form.save()
        self.assertTrue(user.avatar.name.startswith("avatars/"))
        bad = SimpleUploadedFile(
            "avatar.png",
            b"<script>alert(1)</script>",
            content_type="image/png",
        )
        invalid = ProfileForm(
            self.profile_data(), {"avatar": bad}, instance=self.owner
        )
        self.assertFalse(invalid.is_valid())
        self.assertIn("avatar", invalid.errors)

    def test_profile_rejects_oversized_avatar(self):
        buffer = BytesIO()
        Image.new("RGB", (32, 32), "blue").save(buffer, "PNG")
        uploaded = SimpleUploadedFile(
            "large.png", buffer.getvalue(), content_type="image/png"
        )
        uploaded.size = 5 * 1024 * 1024 + 1
        form = ProfileForm(
            self.profile_data(), {"avatar": uploaded}, instance=self.owner
        )
        self.assertFalse(form.is_valid())
        self.assertIn("avatar", form.errors)

    def test_password_change_checks_old_password_and_confirmation(self):
        self.client.force_login(self.owner)
        for old, confirm in (
            ("wrong", "Forest!31415"),
            ("Route!31415", "different"),
        ):
            response = self.client.post(
                reverse("users:change_password"),
                {
                    "old_password": old,
                    "new_password1": "Forest!31415",
                    "new_password2": confirm,
                },
            )
            self.assertTrue(response.context["form"].errors)
        self.owner.refresh_from_db()
        self.assertTrue(self.owner.check_password("Route!31415"))

    def test_password_change_keeps_session(self):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("users:change_password"),
            {
                "old_password": "Route!31415",
                "new_password1": "Forest!31415",
                "new_password2": "Forest!31415",
            },
        )
        self.assertRedirects(
            response, reverse("users:detail", args=[self.owner.pk])
        )
        self.owner.refresh_from_db()
        self.assertTrue(self.owner.check_password("Forest!31415"))
        self.assertEqual(int(self.client.session[SESSION_KEY]), self.owner.pk)

    def test_user_delete_cascades_projects_and_relations(self):
        self.member.favorites.add(self.project)
        self.project.participants.add(self.member)
        self.owner.delete()
        self.assertFalse(Project.objects.filter(pk=self.project.pk).exists())
        self.assertEqual(self.member.favorites.count(), 0)

    def test_seed_demo_is_repeatable(self):
        with patch.dict(
            "os.environ", {"TEAMFINDER_DEMO_PASSWORD": "Forest!31415"}
        ):
            call_command("seed_demo", stdout=StringIO())
            call_command("seed_demo", stdout=StringIO())
        for email in (
            "anna@example.com",
            "maxim@example.com",
            "daria@example.com",
        ):
            user = User.objects.get(email=email)
            self.assertEqual(user.owned_projects.count(), 1)
            self.assertTrue(
                user.owned_projects.first()
                .participants.filter(pk=user.pk)
                .exists()
            )
