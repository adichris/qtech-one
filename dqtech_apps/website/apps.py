from django.apps import AppConfig


class WebsiteConfig(AppConfig):
    name = 'dqtech_apps.website'
    label = 'website'
    verbose_name = 'Public website'
    default_auto_field = 'django.db.models.BigAutoField'
