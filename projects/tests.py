from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.db import IntegrityError, transaction
from django.test import Client
from django.urls import reverse

from common.testing import ApplicationTestCase

from .forms import ProjectForm
from .models import Project


class ProjectTests(ApplicationTestCase):
    def test_public_pages_and_static_files(self):
        self.assertRedirects(self.client.get("/"), reverse("projects:list"))
        for url in (
            reverse("projects:list"),
            reverse("projects:detail", args=[self.project.pk]),
            reverse("users:list"),
            reverse("users:detail", args=[self.owner.pk]),
        ):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        for name in (
            "css/base.css",
            "css/auth.css",
            "css/project_list.css",
            "js/projects.js",
            "js/share.js",
            "images/default-avatar.png",
        ):
            self.assertIsNotNone(finders.find(name), name)

    def test_slashless_urls_and_legacy_list(self):
        for url in (
            "/projects/list",
            "/users/list",
            f"/projects/{self.project.pk}",
            f"/users/{self.owner.pk}",
        ):
            self.assertEqual(self.client.get(url).status_code, 200)
        self.assertRedirects(
            self.client.get("/project/list/"), reverse("projects:list")
        )

    def test_project_pagination_and_newest_first(self):
        for index in range(12):
            Project.objects.create(name=f"Проект {index}", owner=self.owner)
        response = self.client.get(reverse("projects:list"))
        page = response.context["page_obj"]
        self.assertEqual(len(page), 12)
        self.assertEqual(page[0].name, "Проект 11")
        last = self.client.get(reverse("projects:list") + "?page=2").context[
            "page_obj"
        ]
        self.assertEqual(len(last), 1)
        self.assertEqual(last[0].pk, self.project.pk)
        for number in ("bad", "-1", "999999"):
            self.assertEqual(
                self.client.get(
                    reverse("projects:list") + "?page=" + number
                ).status_code,
                200,
            )

    def test_users_pagination_and_newest_first(self):
        for index in range(10):
            get_user_model().objects.create_user(
                email=f"person{index}@example.com",
                password="Route!31415",
                name="Участник",
                surname=str(index),
            )
        response = self.client.get(reverse("users:list"))
        self.assertEqual(len(response.context["page_obj"]), 12)
        self.assertEqual(
            response.context["page_obj"][0].email, "person9@example.com"
        )
        self.assertEqual(
            len(
                self.client.get(reverse("users:list") + "?page=2").context[
                    "page_obj"
                ]
            ),
            1,
        )

    def test_guest_cannot_create_or_edit_project(self):
        for route, args in (
            ("projects:create", []),
            ("projects:edit", [self.project.pk]),
        ):
            url = reverse(route, args=args)
            self.assertRedirects(
                self.client.get(url), reverse("users:login") + "?next=" + url
            )

    def test_project_creation_uses_authenticated_owner_and_adds_participant(
        self,
    ):
        self.client.force_login(self.owner)
        response = self.client.post(
            reverse("projects:create"),
            {
                "name": "Новый проект",
                "description": "Описание",
                "status": "open",
                "owner": self.other.pk,
            },
        )
        project = Project.objects.get(name="Новый проект")
        self.assertEqual(project.owner_id, self.owner.pk)
        self.assertEqual(list(project.participants.all()), [self.owner])
        self.assertRedirects(
            response, reverse("projects:detail", args=[project.pk])
        )

    def test_project_form_rejects_invalid_names_and_status(self):
        for data in (
            {"name": "", "status": "open"},
            {"name": "А" * 201, "status": "open"},
            {"name": "Проект", "status": "draft"},
        ):
            self.assertFalse(ProjectForm(data).is_valid())
        self.assertTrue(
            ProjectForm({"name": "А" * 200, "status": "closed"}).is_valid()
        )

    def test_github_url_validation(self):
        for url in (
            "https://github.com/user/repo",
            "http://github.com/user",
            "",
        ):
            self.assertTrue(
                ProjectForm(
                    {"name": "Проект", "status": "open", "github_url": url}
                ).is_valid()
            )
        for url in (
            "https://github.com.evil.example/repo",
            "https://evil.example/github.com",
            "javascript:alert(1)",
            "https://github.com@evil.example",
            "https://github.com:99999/a",
            "https://www.github.com/repo",
            "not a URL",
        ):
            form = ProjectForm(
                {"name": "Проект", "status": "open", "github_url": url}
            )
            self.assertFalse(form.is_valid(), url)
            self.assertIn("github_url", form.errors)

    def test_edit_is_prefilled_and_saves(self):
        self.client.force_login(self.owner)
        url = reverse("projects:edit", args=[self.project.pk])
        response = self.client.get(url)
        self.assertTrue(response.context["is_edit"])
        self.assertEqual(
            response.context["form"].initial["name"], self.project.name
        )
        response = self.client.post(
            url, {"name": "Переименован", "status": "closed"}
        )
        self.assertRedirects(
            response, reverse("projects:detail", args=[self.project.pk])
        )
        self.project.refresh_from_db()
        self.assertEqual(self.project.name, "Переименован")
        self.assertEqual(self.project.status, "closed")

    def test_other_user_cannot_edit_or_complete(self):
        self.client.force_login(self.member)
        self.assertEqual(
            self.client.get(
                reverse("projects:edit", args=[self.project.pk])
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                reverse("projects:edit", args=[self.project.pk]),
                {"name": "Чужой", "status": "closed"},
            ).status_code,
            403,
        )
        self.assertEqual(
            self.client.post(
                reverse("projects:complete", args=[self.project.pk])
            ).status_code,
            403,
        )
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, "open")

    def test_complete_project_and_repeat_error(self):
        self.client.force_login(self.owner)
        url = reverse("projects:complete", args=[self.project.pk])
        self.assertEqual(
            self.client.post(url).json(),
            {"status": "ok", "project_status": "closed"},
        )
        self.assertEqual(self.client.post(url).status_code, 409)
        self.project.refresh_from_db()
        self.assertEqual(self.project.status, "closed")

    def test_join_and_leave_project(self):
        self.client.force_login(self.member)
        url = reverse("projects:toggle_participate", args=[self.project.pk])
        self.assertEqual(
            self.client.post(url).json(), {"status": "ok", "participant": True}
        )
        self.assertTrue(
            self.project.participants.filter(pk=self.member.pk).exists()
        )
        self.assertEqual(
            self.client.post(url.rstrip("/")).json(),
            {"status": "ok", "participant": False},
        )
        self.assertFalse(
            self.project.participants.filter(pk=self.member.pk).exists()
        )

    def test_owner_cannot_leave_and_closed_project_cannot_be_joined(self):
        url = reverse("projects:toggle_participate", args=[self.project.pk])
        self.client.force_login(self.owner)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.project.status = "closed"
        self.project.save()
        self.client.force_login(self.member)
        self.assertEqual(self.client.post(url).status_code, 409)
        self.project.participants.add(self.member)
        self.assertFalse(self.client.post(url).json()["participant"])

    def test_mutations_require_login_and_post(self):
        for route in (
            "projects:toggle_favorite",
            "projects:toggle_participate",
            "projects:complete",
        ):
            url = reverse(route, args=[self.project.pk])
            self.assertEqual(self.client.post(url).status_code, 401)
            self.assertEqual(self.client.get(url).status_code, 405)

    def test_csrf_cookie_and_protection(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.member)
        url = reverse("projects:toggle_favorite", args=[self.project.pk])
        self.assertEqual(client.post(url).status_code, 403)
        client.get(reverse("projects:list"))
        token = client.cookies["csrftoken"].value
        self.assertEqual(
            client.post(url, HTTP_X_CSRFTOKEN=token).status_code, 200
        )

    def test_favorite_toggle_and_page_privacy(self):
        self.client.force_login(self.owner)
        url = reverse("projects:toggle_favorite", args=[self.project.pk])
        self.assertTrue(self.client.post(url).json()["favorited"])
        self.assertContains(
            self.client.get(reverse("projects:favorites")), self.project.name
        )
        self.client.force_login(self.member)
        self.assertNotContains(
            self.client.get(
                reverse("projects:favorites") + f"?user={self.owner.pk}"
            ),
            self.project.name,
        )
        self.client.force_login(self.owner)
        self.assertFalse(self.client.post(url).json()["favorited"])
        self.assertContains(
            self.client.get(reverse("projects:favorites")),
            "Пока нет избранных проектов",
        )

    def test_favorites_page_requires_login(self):
        url = reverse("projects:favorites")
        self.assertRedirects(
            self.client.get(url), reverse("users:login") + "?next=" + url
        )

    def test_four_filters(self):
        other_project = Project.objects.create(
            name="Другой проект", owner=self.other
        )
        self.owner.favorites.add(other_project)
        other_project.participants.add(self.owner)
        self.member.favorites.add(self.project)
        self.project.participants.add(self.member)
        self.client.force_login(self.owner)
        expected = {
            "owners-of-favorite-projects": {self.other.pk},
            "owners-of-participating-projects": {self.owner.pk, self.other.pk},
            "interested-in-my-projects": {self.member.pk},
            "participants-of-my-projects": {self.owner.pk, self.member.pk},
        }
        for name, ids in expected.items():
            response = self.client.get(reverse("users:list"), {"filter": name})
            self.assertEqual(
                {user.pk for user in response.context["page_obj"]}, ids, name
            )
            self.assertEqual(response.context["active_filter"], name)

    def test_filter_deduplication_and_pagination_prefix(self):
        self.client.force_login(self.owner)
        other = Project.objects.create(name="Второй", owner=self.owner)
        self.project.participants.add(self.member)
        other.participants.add(self.member)
        response = self.client.get(
            reverse("users:list"), {"filter": "participants-of-my-projects"}
        )
        self.assertEqual(
            list(response.context["page_obj"]).count(self.member), 1
        )
        self.assertEqual(
            response.context["query_prefix"],
            "filter=participants-of-my-projects&",
        )

    def test_guest_and_unknown_filters_are_ignored(self):
        for filter_name in ("owners-of-favorite-projects", "unknown"):
            response = self.client.get(
                reverse("users:list"), {"filter": filter_name}
            )
            self.assertEqual(len(response.context["page_obj"]), 3)
            self.assertEqual(response.context["active_filter"], "")
        self.client.force_login(self.owner)
        response = self.client.get(
            reverse("users:list"), {"filter": "unknown"}
        )
        self.assertEqual(len(response.context["page_obj"]), 3)

    def test_missing_records_return_404(self):
        self.client.force_login(self.owner)
        for route in ("projects:detail", "projects:edit", "users:detail"):
            self.assertEqual(
                self.client.get(reverse(route, args=[99999])).status_code, 404
            )
        for route in (
            "projects:complete",
            "projects:toggle_favorite",
            "projects:toggle_participate",
        ):
            self.assertEqual(
                self.client.post(reverse(route, args=[99999])).status_code, 404
            )

    def test_project_status_database_constraint(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Project.objects.filter(pk=self.project.pk).update(status="bad")

    def test_user_text_is_escaped(self):
        self.project.description = '<script>alert("xss")</script>'
        self.project.save()
        response = self.client.get(
            reverse("projects:detail", args=[self.project.pk])
        )
        self.assertContains(response, "&lt;script&gt;")
        self.assertNotContains(response, '<script>alert("xss")</script>')

    def test_admin_pages_and_regular_user_denied(self):
        admin = get_user_model().objects.create_superuser(
            "admin@example.com",
            "Route!31415",
            name="Админ",
            surname="Сайта",
        )
        self.client.force_login(admin)
        for url in (
            "/admin/",
            "/admin/users/user/",
            "/admin/users/user/add/",
            f"/admin/users/user/{self.owner.pk}/change/",
            f"/admin/users/user/{self.owner.pk}/password/",
            "/admin/projects/project/",
        ):
            self.assertEqual(self.client.get(url).status_code, 200, url)
        self.client.force_login(self.member)
        self.assertEqual(self.client.get("/admin/").status_code, 302)

    def test_list_query_count_does_not_grow_per_card(self):
        for index in range(11):
            Project.objects.create(name=f"Проект {index}", owner=self.owner)
        self.client.force_login(self.member)
        with self.assertNumQueries(6):
            self.client.get(reverse("projects:list"))
