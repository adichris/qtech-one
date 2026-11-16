from django.urls import path
from . import views as v
from .settings_views import connections

urlpatterns = [
    path('platforms/<uuid:pk>/open/',v.open_platform,name='open_platform'),
    path('settings/connections/', connections, name='connection_settings'),
    path('platforms/', v.platforms, name='platforms'),
    path('platforms/<uuid:pk>/edit/', v.platform_edit, name='platform_edit'),
]
