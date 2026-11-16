from django.conf import settings
from django.db import models
from dqtech_apps.core.models import TenantRecord


class StudyGroup(TenantRecord):
    title = models.CharField(max_length=160)
    topic = models.CharField(max_length=160)
    description = models.TextField()
    meeting_note = models.CharField(max_length=180)
    members = models.ManyToManyField(settings.AUTH_USER_MODEL, blank=True)
    archived = models.BooleanField(default=False)
    public = models.BooleanField('Show on public website', default=False, db_default=False, help_text='Lists this item on the public DQTECH website.')

    class Meta:
        db_table = "workspace_studygroup"


class DiscussionPost(TenantRecord):
    group = models.ForeignKey('study.StudyGroup', on_delete=models.CASCADE, related_name='posts')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    body = models.TextField()
    hidden = models.BooleanField(default=False)

    class Meta:
        db_table = "workspace_discussionpost"
        ordering = ['-created_at']
