from django.contrib import admin
from dqtech_apps.core.admin import PlatformAdmin, AuditAdmin
from .models import Organisation, Membership

admin.site.register(Organisation,PlatformAdmin)
admin.site.register(Membership,PlatformAdmin)
