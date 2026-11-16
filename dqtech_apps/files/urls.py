from django.urls import path
from . import views as v

urlpatterns = [
    path('attachments/<str:kind>/<uuid:pk>/upload/', v.upload, name='upload'),
    path('attachments/<uuid:pk>/download/', v.download, name='download'),
]
