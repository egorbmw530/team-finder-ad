from . import settings as project_settings

globals().update(
    {
        name: value
        for name, value in vars(project_settings).items()
        if name.isupper()
    }
)

# Быстрые проверки без сервера БД.
# Основная конфигурация всегда использует PostgreSQL.
DATABASES = {
    "default": {"ENGINE": "django.db.backends.sqlite3", "NAME": ":memory:"}
}
PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
