from django.shortcuts import render
from dqtech_apps.organisations.access import workspace_required
from dqtech_apps.organisations.access import require_manager
from dqtech_apps.audit.models import AuditEvent
from django.core.paginator import Paginator


@workspace_required
def activity(request):
    require_manager(request)
    events=AuditEvent.objects.for_org(request.organisation).select_related('actor')
    if request.GET.get('q'):
        events=events.filter(action__icontains=request.GET['q'])
    return render(request,'workspace/activity.html',{'title':'Organisation activity','events':Paginator(events,50).get_page(request.GET.get('page'))})
