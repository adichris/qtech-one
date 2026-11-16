from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_POST
from dqtech_apps.organisations.access import workspace_required
from dqtech_apps.organisations.access import is_operator
from dqtech_apps.organisations.access import require_manager
from dqtech_apps.organisations.models import Membership
from dqtech_apps.services.models import ServiceRequest
from dqtech_apps.services.forms import RequestForm
import csv
from django.urls import reverse
from dqtech_apps.services.models import RequestComment
from dqtech_apps.services.models import Quote
from dqtech_apps.core.forms import TextForm
from dqtech_apps.files.forms import UploadForm
from dqtech_apps.services.forms import QuoteForm
from dqtech_apps.core.actions import audit
from dqtech_apps.core.actions import visible_requests
from dqtech_apps.core.actions import notify
from dqtech_apps.core.actions import form_page


@workspace_required
def requests_list(request):
    qs = visible_requests(request)
    q, status, service = (request.GET.get(key, '').strip() for key in ('q', 'status', 'service'))
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(description__icontains=q))
    if status:
        qs = qs.filter(status=status)
    if service:
        qs = qs.filter(service=service)
    context = {'active': 'requests', 'title': 'Service desk', 'rows': qs.select_related('created_by')[:100],
               'statuses': ServiceRequest.Status.choices, 'services': ServiceRequest.Service.choices}
    template = 'workspace/request_rows.html' if request.headers.get('HX-Request') == 'true' else 'workspace/requests.html'
    return render(request, template, context)


@workspace_required
def request_create(request):
    form = RequestForm(request.POST or None)
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            obj = form.save(commit=False)
            obj.organisation, obj.created_by = request.organisation, request.user
            obj.save()
            audit(request, 'Submitted service request', obj)
        messages.success(request, 'Your request has been submitted.')
        return redirect('request_detail', pk=obj.pk)
    return render(request, 'workspace/form.html', {'form': form, 'title': 'New service request', 'active': 'requests', 'back': '/requests/'})


@workspace_required
def request_detail(request, pk):
    obj = get_object_or_404(visible_requests(request), pk=pk)
    if request.method == 'POST':
        if not is_operator(request):
            raise PermissionDenied
        with transaction.atomic():
            obj = get_object_or_404(visible_requests(request).select_for_update(), pk=pk)
            target = request.POST.get('status')
            transitions = {'new': ['review', 'cancelled'], 'review': ['active', 'cancelled'],
                           'active': ['done', 'cancelled'], 'done': [], 'cancelled': []}
            if target not in transitions[obj.status]:
                messages.error(request, 'That status transition is not available.')
            elif target=='done' and (obj.milestones.exclude(status='done').exists() or obj.deliverables.exclude(status__in=['accepted','superseded']).exists()):
                messages.error(request,'Complete the remaining milestones and obtain deliverable approval before closing this request.')
            else:
                obj.status = target
                if not obj.assigned_to_id:
                    obj.assigned_to = request.user
                obj.save(update_fields=['status', 'assigned_to', 'updated_at'])
                audit(request, f'Request status: {target}', obj)
                from dqtech_apps.core.actions import notify
                notify(request, obj.created_by, f'Request updated: {obj.title}', f'/requests/{obj.pk}/')
                messages.success(request, 'Request updated.')
        return redirect('request_detail', pk=pk)
    from workspace.forms import TextForm, UploadForm
    return render(request, 'workspace/request_detail.html', {'obj': obj, 'active': 'requests', 'title': obj.title,
        'comment_form': TextForm(), 'upload_form': UploadForm(),
        'operators': Membership.objects.filter(organisation=request.organisation, active=True, role__in=['owner','manager','staff']).select_related('user')})


@workspace_required
@require_POST
def request_comment(request, pk):
    obj=get_object_or_404(visible_requests(request),pk=pk)
    form=TextForm(request.POST)
    if form.is_valid():
        with transaction.atomic():
            comment=RequestComment.objects.create(organisation=request.organisation,request=obj,author=request.user,body=form.cleaned_data['body'])
            audit(request,'Added request comment',comment)
            notify(request,obj.created_by,f'New update: {obj.title}',reverse('request_detail',args=[pk]))
            if obj.assigned_to:
                notify(request,obj.assigned_to,f'New message: {obj.title}',reverse('request_detail',args=[pk]))
    else:
        messages.error(request,'Enter a message of at most 10,000 characters.')
    return redirect('request_detail',pk=pk)


@workspace_required
def quote_create(request, pk):
    if not is_operator(request):
        raise PermissionDenied
    obj=get_object_or_404(visible_requests(request),pk=pk)
    form=QuoteForm(request.POST or None,instance=Quote(organisation=request.organisation,request=obj,created_by=request.user))
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            locked=ServiceRequest.objects.select_for_update().get(pk=obj.pk)
            if locked.status in ('done','cancelled') or locked.quotes.filter(status='accepted').exists():
                messages.error(request,'This request is closed or already has an accepted quote.')
            else:
                quote=form.save()
                audit(request,'Issued service quotation',quote)
                notify(request,obj.created_by,f'Quotation ready: {obj.title}',reverse('request_detail',args=[pk]))
                messages.success(request,'Quotation issued.')
        return redirect('request_detail',pk=pk)
    return form_page(request,form,'New quotation',reverse('request_detail',args=[pk]),'requests')


@workspace_required
@require_POST
def quote_decide(request, pk):
    quote=get_object_or_404(Quote.objects.for_org(request.organisation).select_related('request'),pk=pk,request__created_by=request.user)
    with transaction.atomic():
        parent=ServiceRequest.objects.select_for_update().get(pk=quote.request_id)
        quote=Quote.objects.select_for_update().get(pk=pk)
        decision=request.POST.get('decision')
        if decision not in ('accepted','declined'):
            return HttpResponse('Invalid decision',status=400)
        if quote.status!='sent' or quote.valid_until<timezone.localdate() or parent.status in ('done','cancelled') or parent.quotes.filter(status='accepted').exists():
            messages.error(request,'This quotation can no longer be changed.')
        else:
            quote.status,quote.decided_at=decision,timezone.now()
            quote.save(update_fields=['status','decided_at','updated_at'])
            audit(request,f'Quotation {decision}',quote)
            notify(request,quote.created_by,f'Quotation {decision}: {parent.title}',reverse('request_detail',args=[parent.pk]))
            messages.success(request,f'Quotation {decision}.')
    return redirect('request_detail',pk=parent.pk)


@workspace_required
@require_POST
def assign_request(request, pk):
    require_manager(request)
    obj=get_object_or_404(visible_requests(request),pk=pk)
    selected=request.POST.get('membership','')
    if not selected.isdecimal():
        return HttpResponse('Select a valid operator.',status=400)
    member=get_object_or_404(Membership,pk=selected,organisation=request.organisation,active=True,role__in=['owner','manager','staff'])
    with transaction.atomic():
        obj.assigned_to=member.user
        obj.save(update_fields=['assigned_to','updated_at'])
        audit(request,'Assigned service request',obj)
        notify(request,member.user,f'Request assigned: {obj.title}',reverse('request_detail',args=[pk]))
    return redirect('request_detail',pk=pk)


@workspace_required
def export_requests(request):
    if not is_operator(request):
        raise PermissionDenied
    response=HttpResponse(content_type='text/csv')
    response['Content-Disposition']='attachment; filename="service-requests.csv"'
    response['Cache-Control']='private, no-store'
    writer=csv.writer(response)
    writer.writerow(['Reference','Title','Service','Status','Created','Requested date'])
    def cell(value):
        text=str(value or '')
        return "'"+text if text.lstrip().startswith(('=','+','-','@')) else text
    for row in visible_requests(request).iterator():
        writer.writerow([str(row.pk),cell(row.title),row.get_service_display(),row.get_status_display(),row.created_at.isoformat(),str(row.requested_date or '')])
    audit(request,'Exported service requests',request.organisation)
    return response
