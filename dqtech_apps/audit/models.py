from django.conf import settings
from django.db import models
from dqtech_apps.core.models import TenantRecord


class AuditEvent(TenantRecord):
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL)
    action = models.CharField(max_length=160)
    object_ref = models.CharField(max_length=200)

    class Meta:
        db_table = "workspace_auditevent"
        ordering = ['-created_at']
