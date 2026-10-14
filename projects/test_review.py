from django.contrib.auth import get_user_model
from django.urls import resolve, reverse

from common.testing import ApplicationTestCase

from .models import Project

User = get_user_model()


class ProjectReviewTests(ApplicationTestCase):
    def test_absolute_url_matches_detail_route(self):
        url = self.project.get_absolute_url()
        self.assertEqual(
            url, reverse("projects:detail", args=[self.project.pk])
        )
        self.assertEqual(resolve(url).view_name, "projects:detail")
        self.assertContains(self.client.get(url), self.project.name)

    def test_admin_has_view_on_site_link(self):
        admin = User.objects.create_superuser(
            "admin@example.com", "Route!31415", name="Админ", surname="Сайта"
        )
        self.client.force_login(admin)
        response = self.client.get(
            reverse("admin:projects_project_change", args=[self.project.pk])
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'class="viewsitelink"')
        url = response.context["absolute_url"]
        self.assertEqual(
            self.client.get(url)["Location"],
            "http://testserver" + self.project.get_absolute_url(),
        )

    def test_get_project_forms_does_not_create_or_change_data(self):
        self.client.force_login(self.owner)
        before = list(Project.objects.values())
        for route, args in (
            ("projects:create", []),
            ("projects:edit", [self.project.pk]),
        ):
            response = self.client.get(
                reverse(route, args=args),
                {"name": "Подмена", "status": "closed"},
            )
            self.assertEqual(response.status_code, 200)
            self.assertFalse(response.context["form"].is_bound)
            self.assertFalse(response.context["form"].errors)
            self.assertEqual(list(Project.objects.values()), before)

    def test_empty_post_project_forms_show_required_errors(self):
        self.client.force_login(self.owner)
        before = list(Project.objects.values())
        for route, args in (
            ("projects:create", []),
            ("projects:edit", [self.project.pk]),
        ):
            response = self.client.post(reverse(route, args=args), {})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.context["form"].is_bound)
            self.assertIn("name", response.context["form"].errors)
            self.assertEqual(list(Project.objects.values()), before)
