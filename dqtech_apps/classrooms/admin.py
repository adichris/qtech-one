from django.contrib import admin
from dqtech_apps.core.admin import PlatformAdmin, AuditAdmin
from .models import ClassroomSession, Booking

admin.site.register(ClassroomSession,PlatformAdmin)
admin.site.register(Booking,PlatformAdmin)
