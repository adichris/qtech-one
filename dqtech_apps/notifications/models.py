from django.conf import settings
from django.db import models
from dqtech_apps.core.models import TenantRecord


class Notification(TenantRecord):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    title = models.CharField(max_length=200)
    url = models.CharField(max_length=300, default='/')
    read = models.BooleanField(default=False)

    class Meta:
        db_table = "workspace_notification"
        ordering = ['-created_at']


class EmailPreference(models.Model):
    """Per-person email alert settings. Missing row means alerts are on."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='email_preference')
    email_alerts = models.BooleanField('Email me when I get a notification', default=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f'{self.user} · {"on" if self.email_alerts else "off"}'
