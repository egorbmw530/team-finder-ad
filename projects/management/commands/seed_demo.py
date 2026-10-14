import os
from getpass import getpass

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from projects.models import Project

User = get_user_model()


class Command(BaseCommand):
    help = (
        "Создать трёх демонстрационных участников и их проекты "
        "без перезаписи данных."
    )

    @transaction.atomic
    def handle(self, *args, **options):
        profiles = [
            (
                "anna@example.com",
                "Анна",
                "Соколова",
                "Карта прогулок",
                "Собираем интересные маршруты по городу. "
                "Нужны разработчик и дизайнер.",
            ),
            (
                "maxim@example.com",
                "Максим",
                "Орлов",
                "Книжный клуб",
                "Приложение для обсуждения прочитанных книг "
                "и поиска новых авторов.",
            ),
            (
                "daria@example.com",
                "Дарья",
                "Белова",
                "Трекер привычек",
                "Небольшой сервис, который помогает выполнять "
                "ежедневные задачи.",
            ),
        ]
        password = os.environ.get("TEAMFINDER_DEMO_PASSWORD")
        if User.objects.filter(
            email__in=[item[0] for item in profiles]
        ).count() < len(profiles):
            if not password:
                password = getpass("Пароль демонстрационных аккаунтов: ")
            try:
                validate_password(password)
            except ValidationError as error:
                raise CommandError("; ".join(error.messages)) from error

        users = []
        projects = []
        for email, name, surname, title, description in profiles:
            user = User.objects.filter(email=email).first()
            if user is None:
                user = User.objects.create_user(
                    email=email,
                    password=password,
                    name=name,
                    surname=surname,
                    about="Участник демонстрационного проекта.",
                )
            project, _ = Project.objects.get_or_create(
                owner=user,
                name=title,
                defaults={"description": description},
            )
            project.participants.add(user)
            users.append(user)
            projects.append(project)

        projects[0].participants.add(users[1])
        users[1].favorites.add(projects[0])
        users[0].favorites.add(projects[2])
        self.stdout.write(
            self.style.SUCCESS(
                "Данные готовы: anna@example.com, maxim@example.com, "
                "daria@example.com."
            )
        )
