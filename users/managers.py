from django.contrib.auth.base_user import BaseUserManager


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError("Укажите email.")
        user = self.model(
            email=self.normalize_email(email).lower(), **extra_fields
        )
        user.set_password(password)
        user.full_clean(exclude=["avatar"])
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_active", True)
        if not extra_fields["is_staff"] or not extra_fields["is_superuser"]:
            raise ValueError(
                "Администратору нужны is_staff=True и is_superuser=True."
            )
        return self.create_user(email, password, **extra_fields)
