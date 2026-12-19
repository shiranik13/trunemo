from django.apps import AppConfig
from django.contrib.admin.apps import AdminConfig


class SecurityConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "security"

    def ready(self):
        from . import signals  # noqa: F401


class SecureAdminConfig(AdminConfig):
    default_site = "security.admin.SecureAdminSite"
