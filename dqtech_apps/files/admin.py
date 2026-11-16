from django.contrib import admin
from dqtech_apps.core.admin import PlatformAdmin, AuditAdmin
from .models import Attachment

admin.site.register(Attachment,PlatformAdmin)
