from django.urls import path
from . import views as v

urlpatterns = [
    path('home/', v.home, name='site_home'),
    path('about/', v.about, name='site_about'),
    path('programmes/', v.programmes, name='site_programmes'),
    path('programmes/<slug:slug>/', v.programme_detail, name='site_programme'),
    path('people/', v.people, name='site_people'),
    path('people/<slug:slug>/', v.person_detail, name='site_person'),
    path('wifi/', v.wifi, name='site_wifi'),
    path('request-work/', v.request_work, name='site_request'),
    path('request-work/received/', v.request_done, name='site_request_done'),
    path('courses/', v.public_courses, name='site_courses'),
    path('courses/<uuid:pk>/', v.public_course, name='site_course'),
    path('events/', v.public_events, name='site_events'),
    path('community/', v.public_community, name='site_community'),
    path('prices/', v.public_prices, name='site_prices'),
    path('enquiries/', v.enquiries, name='enquiries'),
    path('enquiries/<uuid:pk>/', v.enquiry_detail, name='enquiry_detail'),
    path('enquiries/<uuid:pk>/convert/', v.enquiry_convert, name='enquiry_convert'),
]
