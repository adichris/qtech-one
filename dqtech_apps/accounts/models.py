from django.conf import settings
from django.db import models
from dqtech_apps.core.models import TenantRecord


class Invitation(TenantRecord):
    email = models.EmailField()
    role = models.CharField(max_length=16, choices=[('manager', 'Manager'), ('staff', 'Staff'), ('member', 'Member')], default='member')
    invited_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    accepted_at = models.DateTimeField(null=True, blank=True)
    revoked = models.BooleanField(default=False)

    class Meta:
        db_table = "workspace_invitation"


class LoginWindow(models.Model):
    key = models.CharField(max_length=64, primary_key=True)
    count = models.PositiveIntegerField(default=0)
    expires_at = models.DateTimeField(db_index=True)

    class Meta:
        db_table = "workspace_loginwindow"
