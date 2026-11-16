from django.apps import AppConfig

class NotificationsConfig(AppConfig):
    name="dqtech_apps.notifications"
    default_auto_field="django.db.models.BigAutoField"

    def ready(self):
        from . import signals  # noqa: F401
