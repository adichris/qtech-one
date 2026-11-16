from django.conf import settings
from django.db import models
from django.core.validators import MinValueValidator
from dqtech_apps.core.models import TenantRecord


class ServiceRequest(TenantRecord):
    class Service(models.TextChoices):
        DRONE = 'drone', 'Drone services'
        RESEARCH = 'research', 'Research support'
        INSTITUTION = 'institution', 'Institutional support'
        TELEGENIC = 'telegenic', 'Telegenic training'
        WEB = 'web', 'Websites & software'
    class Status(models.TextChoices):
        NEW = 'new', 'Submitted'
        REVIEW = 'review', 'In review'
        ACTIVE = 'active', 'In progress'
        DONE = 'done', 'Completed'
        CANCELLED = 'cancelled', 'Cancelled'
    title = models.CharField(max_length=180)
    service = models.CharField(max_length=20, choices=Service.choices)
    description = models.TextField()
    location = models.CharField(max_length=180, blank=True)
    requested_date = models.DateField(null=True, blank=True)
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.NEW)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='service_requests')
    assigned_to = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name='assigned_requests')

    class Meta:
        db_table = "workspace_servicerequest"
        ordering = ['-created_at']

    def __str__(self):
        return self.title


class RequestComment(TenantRecord):
    request = models.ForeignKey('services.ServiceRequest', on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    body = models.TextField()

    class Meta:
        db_table = "workspace_requestcomment"
        ordering = ['created_at']


class Quote(TenantRecord):
    request = models.ForeignKey('services.ServiceRequest', on_delete=models.CASCADE, related_name='quotes')
    description = models.TextField()
    amount = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    currency = models.CharField(max_length=3, default='GHS')
    valid_until = models.DateField()
    status = models.CharField(max_length=12, choices=[('sent', 'Awaiting decision'), ('accepted', 'Accepted'), ('declined', 'Declined'),('superseded','Superseded')], default='sent')
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    decided_at = models.DateTimeField(null=True, blank=True)
    revision = models.PositiveIntegerField(default=1)
    supersedes = models.OneToOneField('self',null=True,blank=True,on_delete=models.PROTECT,related_name='replacement')

    class Meta:
        db_table = "workspace_quote"


class ServiceBrief(TenantRecord):
    request=models.OneToOneField(ServiceRequest,on_delete=models.CASCADE,related_name='brief')
    work_type=models.CharField(max_length=40,choices=[('survey','Drone survey'),('drone_training','Drone training'),
        ('maintenance','Drone servicing'),('data_analysis','Research data analysis'),('research_writing','Research writing support'),
        ('digital_support','Institutional digital support'),('camera_training','Telegenic training')])
    objectives=models.TextField()
    delivery_format=models.CharField(max_length=180,blank=True)
    equipment_reference=models.CharField(max_length=180,blank=True)
    site_or_dataset=models.CharField(max_length=250,blank=True)
    operational_notes=models.TextField(blank=True)


class Milestone(TenantRecord):
    request=models.ForeignKey(ServiceRequest,on_delete=models.CASCADE,related_name='milestones')
    title=models.CharField(max_length=180)
    description=models.TextField(blank=True)
    due_at=models.DateTimeField()
    assigned_to=models.ForeignKey(settings.AUTH_USER_MODEL,null=True,blank=True,on_delete=models.SET_NULL)
    status=models.CharField(max_length=16,choices=[('planned','Planned'),('active','In progress'),('done','Completed')],default='planned')
    completed_at=models.DateTimeField(null=True,blank=True)

    class Meta:
        ordering=['due_at','created_at']


class Deliverable(TenantRecord):
    request=models.ForeignKey(ServiceRequest,on_delete=models.CASCADE,related_name='deliverables')
    attachment=models.OneToOneField('files.Attachment',on_delete=models.PROTECT)
    title=models.CharField(max_length=180)
    notes=models.TextField(blank=True)
    submitted_by=models.ForeignKey(settings.AUTH_USER_MODEL,on_delete=models.PROTECT,related_name='submitted_deliverables')
    status=models.CharField(max_length=16,choices=[('submitted','Awaiting approval'),('accepted','Accepted'),('changes','Changes requested'),('superseded','Superseded')],default='submitted')
    supersedes=models.OneToOneField('self',null=True,blank=True,on_delete=models.PROTECT,related_name='replacement')
    review_notes=models.TextField(blank=True)
    reviewed_at=models.DateTimeField(null=True,blank=True)

    def clean(self):
        super().clean()
        from django.core.exceptions import ValidationError
        if self.attachment_id and self.request_id and self.attachment.request_id!=self.request_id:
            raise ValidationError({'attachment':'Select an attachment from this service request.'})
        if self.supersedes_id and self.supersedes.request_id!=self.request_id:
            raise ValidationError({'supersedes':'Select a previous version from this service request.'})
