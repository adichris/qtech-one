from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from dqtech_apps.core.models import TenantRecord


class ClassroomSession(TenantRecord):
    title = models.CharField(max_length=160)
    venue = models.CharField(max_length=180, default='UENR Hall 2 · Digital Quotient WiFi')
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    capacity = models.PositiveIntegerField(default=30, validators=[MinValueValidator(1)])
    host = models.CharField(max_length=120)
    cancelled = models.BooleanField(default=False)
    public = models.BooleanField('Show on public website', default=False, db_default=False, help_text='Lists this item on the public DQTECH website.')

    class Meta:
        db_table = "workspace_classroomsession"
        ordering = ['starts_at']
        constraints = [models.CheckConstraint(condition=models.Q(ends_at__gt=models.F('starts_at')), name='session_positive_duration')]


class Booking(TenantRecord):
    session = models.ForeignKey('classrooms.ClassroomSession', on_delete=models.CASCADE, related_name='bookings')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    attended = models.BooleanField(default=False)

    class Meta:
        db_table = "workspace_booking"
        constraints = [models.UniqueConstraint(fields=['session', 'user'], name='unique_booking')]
