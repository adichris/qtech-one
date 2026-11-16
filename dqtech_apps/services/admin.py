from django.contrib import admin
from dqtech_apps.core.admin import PlatformAdmin, AuditAdmin
from .models import ServiceRequest, RequestComment, Quote, ServiceBrief, Milestone, Deliverable

admin.site.register(ServiceRequest,PlatformAdmin)
admin.site.register(RequestComment,PlatformAdmin)
admin.site.register(Quote,PlatformAdmin)
admin.site.register(ServiceBrief,PlatformAdmin)
admin.site.register(Milestone,PlatformAdmin)
admin.site.register(Deliverable,PlatformAdmin)
