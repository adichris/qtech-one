from django.urls import include, path
from . import shell as v
from dqtech_apps.website import views as site

urlpatterns = [
    path('', include('dqtech_apps.website.urls')),
    path('', include('dqtech_apps.services.urls')),
    path('', include('dqtech_apps.academy.urls')),
    path('', include('dqtech_apps.study.urls')),
    path('', include('dqtech_apps.classrooms.urls')),
    path('', include('dqtech_apps.directory.urls')),
    path('', include('dqtech_apps.integrations.urls')),
    path('', include('dqtech_apps.accounts.urls')),
    path('', include('dqtech_apps.organisations.urls')),
    path('', include('dqtech_apps.files.urls')),
    path('', include('dqtech_apps.notifications.urls')),
    path('', include('dqtech_apps.audit.urls')),
    path('edit/<str:kind>/<uuid:pk>/', v.content_edit, name='content_edit'),
    path('archive/<str:kind>/<uuid:pk>/', v.archive_content, name='archive_content'),
    path('', site.root, name='overview'),
    path('search/', v.search, name='search'),
    path('create/<slug:kind>/', v.content_create, name='content_create'),
]
