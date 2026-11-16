from django.urls import path
from . import views as v

urlpatterns = [
    path('study/<uuid:pk>/', v.group_detail, name='group_detail'),
    path('discussions/<uuid:pk>/moderate/', v.moderate_post, name='moderate_post'),
    path('study/', v.study, name='study'),
    path('study/<uuid:pk>/join/', v.join_group, name='join_group'),
]
