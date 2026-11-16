from django.urls import path
from . import views as v

urlpatterns = [
    path('directory/<uuid:pk>/history/', v.price_history, name='price_history'),
    path('directory/sources/', v.price_sources, name='price_sources'),
    path('directory/sources/<uuid:pk>/toggle/', v.source_toggle, name='source_toggle'),
    path('directory/', v.directory, name='directory'),
]
