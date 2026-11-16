from django.urls import path
from . import views as v

urlpatterns = [
    path('activity/', v.activity, name='activity'),
]
