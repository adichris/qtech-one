from django.contrib import admin
from dqtech_apps.core.admin import PlatformAdmin, AuditAdmin
from .models import ExternalPlatform, IntegrationSettings

admin.site.register(ExternalPlatform,PlatformAdmin)
admin.site.register(IntegrationSettings,PlatformAdmin)
