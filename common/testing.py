from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from projects.models import Project

User = get_user_model()


@override_settings(
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"]
)
class ApplicationTestCase(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.media_directory = TemporaryDirectory(prefix="teamfinder-tests-")
        cls.media_settings = override_settings(
            MEDIA_ROOT=cls.media_directory.name
        )
        cls.media_settings.enable()
        cls.addClassCleanup(cls.media_directory.cleanup)
        cls.addClassCleanup(cls.media_settings.disable)
        super().setUpClass()

    @classmethod
    def setUpTestData(cls):
        cls.owner = User.objects.create_user(
            email="owner@example.com",
            password="Route!31415",
            name="Анна",
            surname="Иванова",
        )
        cls.member = User.objects.create_user(
            email="member@example.com",
            password="Route!31415",
            name="Максим",
            surname="Орлов",
        )
        cls.other = User.objects.create_user(
            email="other@example.com",
            password="Route!31415",
            name="Дарья",
            surname="Белова",
        )
        cls.project = Project.objects.create(
            name="Карта города", owner=cls.owner
        )
        cls.project.participants.add(cls.owner)

    def profile_data(self, **changes):
        data = {
            "name": self.owner.name,
            "surname": self.owner.surname,
            "email": self.owner.email,
            "phone": "",
            "github_url": "",
            "about": "",
        }
        return data | changes
