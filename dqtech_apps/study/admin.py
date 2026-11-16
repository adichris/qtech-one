from django.contrib import admin
from dqtech_apps.core.admin import PlatformAdmin, AuditAdmin
from .models import StudyGroup, DiscussionPost

admin.site.register(StudyGroup,PlatformAdmin)
admin.site.register(DiscussionPost,PlatformAdmin)
