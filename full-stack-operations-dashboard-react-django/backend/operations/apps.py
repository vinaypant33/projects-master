from django.apps import AppConfig
from django.db.models.signals import post_migrate


class OperationsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "operations"

    def ready(self):
        from .access import ensure_roles

        # after auth has created the permission rows for every app
        post_migrate.connect(ensure_roles, sender=self)
