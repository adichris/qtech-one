from django.urls import path
from . import views as v

urlpatterns = [
    path('classroom/<uuid:pk>/attendance/', v.attendance, name='attendance'),
    path('classroom/', v.classroom, name='classroom'),
    path('classroom/<uuid:pk>/book/', v.book, name='book'),
]
