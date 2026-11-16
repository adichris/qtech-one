from django.contrib import admin
from dqtech_apps.core.admin import PlatformAdmin, AuditAdmin
from .models import Invitation, LoginWindow

admin.site.register(Invitation,PlatformAdmin)
admin.site.register(LoginWindow,AuditAdmin)
