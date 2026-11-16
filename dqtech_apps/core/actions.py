from django.shortcuts import render
from dqtech_apps.audit.models import AuditEvent
from dqtech_apps.notifications.models import Notification
from dqtech_apps.services.models import ServiceRequest
from dqtech_apps.organisations.access import is_operator


def audit(request, action, obj):
    AuditEvent.objects.create(organisation=request.organisation, actor=request.user, action=action, object_ref=str(obj.pk))


def visible_requests(request):
    qs = ServiceRequest.objects.for_org(request.organisation)
    return qs if is_operator(request) else qs.filter(created_by=request.user)


def notify(request, user, title, url):
    if user.pk != request.user.pk:
        Notification.objects.create(organisation=request.organisation, user=user, title=title[:200], url=url)


def manager(request):
    return request.membership.role in ('owner', 'manager')


def form_page(request, form, title, back, active='', **extra):
    return render(request, 'workspace/form.html', {'form': form, 'title': title, 'back': back, 'active': active, **extra})
