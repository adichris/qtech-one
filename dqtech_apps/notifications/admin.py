from django.contrib import admin
from dqtech_apps.core.admin import PlatformAdmin, AuditAdmin
from .models import Notification

admin.site.register(Notification,PlatformAdmin)
