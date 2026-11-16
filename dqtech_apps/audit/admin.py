from django.contrib import admin
from dqtech_apps.core.admin import PlatformAdmin, AuditAdmin
from .models import AuditEvent

admin.site.register(AuditEvent,AuditAdmin)
