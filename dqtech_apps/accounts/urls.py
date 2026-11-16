from django.urls import path
from . import views as v

urlpatterns = [
    path('profile/', v.profile, name='profile'),
    path('team/invite/', v.invite, name='invite'),
    path('team/invites/<uuid:pk>/revoke/', v.revoke_invite, name='revoke_invite'),
    path('join/<str:token>/', v.accept_invite, name='accept_invite'),
]
