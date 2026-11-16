from django.urls import path
from . import views as v
from . import operations as ops

urlpatterns = [
    path('requests/<uuid:pk>/project/',ops.project,name='service_project'),
    path('requests/<uuid:pk>/brief/',ops.brief_edit,name='service_brief'),
    path('requests/<uuid:pk>/milestones/new/',ops.milestone_edit,name='milestone_create'),
    path('requests/<uuid:pk>/milestones/<uuid:item>/',ops.milestone_edit,name='milestone_edit'),
    path('milestones/<uuid:pk>/status/',ops.milestone_status,name='milestone_status'),
    path('requests/<uuid:pk>/deliverables/new/',ops.deliverable_submit,name='deliverable_submit'),
    path('deliverables/<uuid:pk>/review/',ops.deliverable_review,name='deliverable_review'),
    path('quotes/<uuid:pk>/revise/',ops.quote_revise,name='quote_revise'),
    path('requests/export/', v.export_requests, name='export_requests'),
    path('requests/<uuid:pk>/comment/', v.request_comment, name='request_comment'),
    path('requests/<uuid:pk>/quote/', v.quote_create, name='quote_create'),
    path('requests/<uuid:pk>/assign/', v.assign_request, name='assign_request'),
    path('quotes/<uuid:pk>/decision/', v.quote_decide, name='quote_decide'),
    path('requests/', v.requests_list, name='requests'),
    path('requests/new/', v.request_create, name='request_create'),
    path('requests/<uuid:pk>/', v.request_detail, name='request_detail'),
]
