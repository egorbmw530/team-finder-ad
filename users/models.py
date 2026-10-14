from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.db.models.functions import Lower
from django.utils import timezone

from common.constants import (
    AVATAR_PATH_MAX_LENGTH,
    EMAIL_MAX_LENGTH,
    URL_MAX_LENGTH,
    USER_ABOUT_MAX_LENGTH,
    USER_NAME_MAX_LENGTH,
    USER_PHONE_MAX_LENGTH,
)
from common.validators import (
    normalize_phone,
    validate_github_url,
    validate_phone,
)

from .avatars import avatar_path, initial_avatar
from .managers import UserManager


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(
        "Email", max_length=EMAIL_MAX_LENGTH, unique=True
    )
    name = models.CharField("Имя", max_length=USER_NAME_MAX_LENGTH)
    surname = models.CharField("Фамилия", max_length=USER_NAME_MAX_LENGTH)
    avatar = models.ImageField(
        "Аватар", max_length=AVATAR_PATH_MAX_LENGTH, upload_to=avatar_path
    )
    phone = models.CharField(
        "Телефон",
        max_length=USER_PHONE_MAX_LENGTH,
        blank=True,
        null=True,
        unique=True,
        validators=[validate_phone],
    )
    github_url = models.URLField(
        "GitHub",
        max_length=URL_MAX_LENGTH,
        blank=True,
        validators=[validate_github_url],
    )
    about = models.TextField(
        "О себе", max_length=USER_ABOUT_MAX_LENGTH, blank=True
    )
    date_joined = models.DateTimeField(
        "Дата регистрации", default=timezone.now
    )
    is_active = models.BooleanField("Активен", default=True)
    is_staff = models.BooleanField("Доступ к админ-панели", default=False)
    favorites = models.ManyToManyField(
        "projects.Project",
        related_name="interested_users",
        blank=True,
        verbose_name="Избранные проекты",
    )

    objects = UserManager()
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["name", "surname"]

    class Meta:
        ordering = ["-date_joined", "-pk"]
        verbose_name = "участник"
        verbose_name_plural = "участники"
        constraints = [
            models.UniqueConstraint(
                Lower("email"), name="user_email_lower_unique"
            )
        ]

    def clean(self):
        super().clean()
        self.email = self.email.strip().lower()
        self.phone = normalize_phone(self.phone)

    def save(self, *args, **kwargs):
        self.email = self.email.strip().lower()
        self.phone = normalize_phone(self.phone)
        if not self.avatar:
            self.avatar.save(
                "initial.png", initial_avatar(self.name), save=False
            )
        super().save(*args, **kwargs)

    def get_full_name(self):
        return f"{self.name} {self.surname}".strip()

    def get_short_name(self):
        return self.name

    def __str__(self):
        return f"{self.get_full_name()} ({self.email})"
