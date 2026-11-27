from django.urls import path
from . import views as v

urlpatterns = [
    path('team/<int:pk>/active/', v.member_active, name='member_active'),
    path('team/', v.team, name='team'),
    path('team/<int:pk>/role/', v.member_role, name='member_role'),
    path('organisation/switch/', v.switch_org, name='switch_org'),
    path('setup/workspace/', v.workspace_setup, name='workspace_setup'),
]
