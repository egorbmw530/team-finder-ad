from django.test import RequestFactory

from projects.models import Project

from .testing import ApplicationTestCase
from .views import page_context


class PaginationTests(ApplicationTestCase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        Project.objects.bulk_create(
            [
                Project(name=f"Проект {number}", owner=cls.owner)
                for number in range(12)
            ]
        )

    def test_default_page_size(self):
        request = RequestFactory().get("/projects/list/")
        context = page_context(request, Project.objects.all(), "projects")
        self.assertEqual(context["page_obj"].paginator.per_page, 12)
        self.assertEqual(len(context["projects"]), 12)
        self.assertEqual(context["page_obj"].paginator.count, 13)

    def test_custom_page_size_preserves_query_parameters(self):
        request = RequestFactory().get(
            "/projects/list/",
            {"page": "2", "filter": "active", "q": "C++"},
        )
        context = page_context(
            request, Project.objects.all(), "projects", page_size=2
        )
        self.assertEqual(context["page_obj"].paginator.per_page, 2)
        self.assertEqual(context["page_obj"].number, 2)
        self.assertEqual(len(context["projects"]), 2)
        self.assertEqual(context["query_prefix"], "filter=active&q=C%2B%2B&")

    def test_custom_page_size_and_invalid_page(self):
        request = RequestFactory().get("/projects/list/", {"page": "bad"})
        context = page_context(request, Project.objects.all(), "projects", 3)
        self.assertEqual(context["page_obj"].number, 1)
        self.assertEqual(len(context["projects"]), 3)
