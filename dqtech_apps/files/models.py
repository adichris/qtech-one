import uuid
from django.conf import settings
from django.db import models
from dqtech_apps.core.models import TenantRecord


def private_upload(instance, filename):
    from pathlib import Path
    return f'{instance.organisation_id}/{uuid.uuid4().hex}{Path(filename).suffix.lower()}'


class Attachment(TenantRecord):
    course=models.ForeignKey('academy.Course',null=True,blank=True,on_delete=models.CASCADE,related_name='attachments')
    request = models.ForeignKey('services.ServiceRequest', null=True, blank=True, on_delete=models.CASCADE, related_name='attachments')
    group = models.ForeignKey('study.StudyGroup', null=True, blank=True, on_delete=models.CASCADE, related_name='attachments')
    uploaded_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    file = models.FileField(upload_to=private_upload)
    original_name = models.CharField(max_length=200)
    size = models.PositiveIntegerField()

    class Meta:
        db_table = "workspace_attachment"
        constraints = [models.CheckConstraint(condition=(models.Q(request__isnull=False,group__isnull=True,course__isnull=True) | models.Q(request__isnull=True,group__isnull=False,course__isnull=True) | models.Q(request__isnull=True,group__isnull=True,course__isnull=False)),name='attachment_single_parent')]
