from django.contrib import admin
from dqtech_apps.core.admin import PlatformAdmin, AuditAdmin
from .models import Course, Enrollment, Lesson, LessonCompletion, Question, QuizAttempt, Certificate, CourseResource

admin.site.register(Course,PlatformAdmin)
admin.site.register(Enrollment,PlatformAdmin)
admin.site.register(Lesson,PlatformAdmin)
admin.site.register(LessonCompletion,PlatformAdmin)
admin.site.register(Question,PlatformAdmin)
admin.site.register(QuizAttempt,PlatformAdmin)
admin.site.register(Certificate,AuditAdmin)
admin.site.register(CourseResource,PlatformAdmin)
