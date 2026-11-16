from django.urls import path
from . import views as v

urlpatterns = [
    path('academy/<uuid:pk>/resources/new/',v.course_resource,name='course_resource'),
    path('academy/<uuid:pk>/resources/<uuid:item>/',v.course_resource,name='course_resource_edit'),
    path('academy/<uuid:pk>/learners/',v.learner_report,name='learner_report'),
    path('certificates/<uuid:pk>/revoke/',v.certificate_revoke,name='certificate_revoke'),
    path('verify/certificate/<str:token>/',v.certificate_verify,name='certificate_verify'),
    path('academy/<uuid:pk>/', v.course_detail, name='course_detail'),
    path('academy/<uuid:pk>/quiz/', v.quiz, name='quiz'),
    path('academy/<uuid:pk>/add/<str:kind>/', v.course_content, name='course_content'),
    path('academy/<uuid:pk>/edit/<str:kind>/<uuid:item>/', v.course_content, name='course_content_edit'),
    path('lessons/<uuid:pk>/', v.lesson_detail, name='lesson_detail'),
    path('certificates/<uuid:pk>/', v.certificate, name='certificate'),
    path('academy/', v.academy, name='academy'),
    path('academy/<uuid:pk>/enroll/', v.enroll, name='enroll'),
]
