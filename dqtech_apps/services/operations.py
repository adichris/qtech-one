from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404,redirect,render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from dqtech_apps.organisations.access import workspace_required,is_operator
from dqtech_apps.core.actions import audit,notify,visible_requests,form_page
from .models import ServiceRequest,ServiceBrief,Milestone,Deliverable,Quote
from .forms import BriefForm,MilestoneForm,DeliverableForm,DeliverableReviewForm,QuoteForm


def operator(request):
    if not is_operator(request):
        raise PermissionDenied('This action requires a service operator.')


@workspace_required
def project(request,pk):
    obj=get_object_or_404(visible_requests(request),pk=pk)
    return render(request,'services/project.html',{'title':f'Project · {obj.title}','active':'requests','obj':obj,
        'milestones':obj.milestones.select_related('assigned_to'),'deliverables':obj.deliverables.select_related('attachment','submitted_by'),
        'brief':ServiceBrief.objects.for_org(request.organisation).filter(request=obj).first()})


@workspace_required
def brief_edit(request,pk):
    operator(request)
    obj=get_object_or_404(visible_requests(request),pk=pk)
    instance=ServiceBrief.objects.for_org(request.organisation).filter(request=obj).first() or ServiceBrief(organisation=request.organisation,request=obj)
    form=BriefForm(request.POST or None,instance=instance,service=obj.service)
    if request.method=='POST' and form.is_valid():
        with transaction.atomic():
            ServiceRequest.objects.select_for_update().get(pk=pk)
            existing=ServiceBrief.objects.filter(request=obj).first()
            if existing:
                for key,value in form.cleaned_data.items():
                    setattr(existing,key,value)
                existing.save()
            else:
                form.save()
            audit(request,'Updated service brief',obj)
        return redirect('service_project',pk=pk)
    return form_page(request,form,'Service brief',reverse('service_project',args=[pk]),'requests')


@workspace_required
def milestone_edit(request,pk,item=None):
    operator(request)
    obj=get_object_or_404(visible_requests(request),pk=pk)
    instance=get_object_or_404(Milestone.objects.for_org(request.organisation),pk=item,request=obj) if item else Milestone(organisation=request.organisation,request=obj)
    form=MilestoneForm(request.POST or None,instance=instance,organisation=request.organisation)
    if request.method=='POST' and form.is_valid():
        with transaction.atomic():
            locked=ServiceRequest.objects.select_for_update().get(pk=pk)
            if locked.status in ('done','cancelled'):
                messages.error(request,'Closed requests cannot have their schedule changed.')
            else:
                milestone=form.save()
                audit(request,'Scheduled service milestone',milestone)
                if milestone.assigned_to:
                    notify(request,milestone.assigned_to,f'Milestone assigned: {milestone.title}',reverse('service_project',args=[pk]))
                return redirect('service_project',pk=pk)
    return form_page(request,form,'Schedule milestone',reverse('service_project',args=[pk]),'requests')


@workspace_required
@require_POST
def milestone_status(request,pk):
    operator(request)
    milestone=get_object_or_404(Milestone.objects.for_org(request.organisation),pk=pk)
    with transaction.atomic():
        parent=ServiceRequest.objects.select_for_update().get(pk=milestone.request_id)
        milestone=Milestone.objects.select_for_update().get(pk=pk)
        target=request.POST.get('status')
        allowed={'planned':['active'],'active':['done'],'done':[]}
        if target not in allowed[milestone.status] or parent.status in ('done','cancelled'):
            return HttpResponse('This milestone transition is not available.',status=400)
        milestone.status=target
        milestone.completed_at=timezone.now() if target=='done' else None
        milestone.save(update_fields=['status','completed_at','updated_at'])
        audit(request,f'Milestone {target}',milestone)
        notify(request,parent.created_by,f'Milestone updated: {milestone.title}',reverse('service_project',args=[parent.pk]))
    return redirect('service_project',pk=parent.pk)


@workspace_required
def deliverable_submit(request,pk):
    operator(request)
    obj=get_object_or_404(visible_requests(request),pk=pk)
    instance=Deliverable(organisation=request.organisation,request=obj,submitted_by=request.user)
    form=DeliverableForm(request.POST or None,instance=instance,service_request=obj)
    if request.method=='POST' and form.is_valid():
        with transaction.atomic():
            locked=ServiceRequest.objects.select_for_update().get(pk=pk)
            if locked.status in ('done','cancelled'):
                messages.error(request,'This request is closed.')
            elif Deliverable.objects.filter(attachment=form.cleaned_data['attachment']).exists():
                form.add_error('attachment','This file is already a submitted deliverable. Upload a new version.')
            elif form.cleaned_data.get('supersedes') and (form.cleaned_data['supersedes'].status!='changes' or Deliverable.objects.filter(supersedes=form.cleaned_data['supersedes']).exists()):
                form.add_error('supersedes','This version can no longer be replaced.')
            else:
                obj=form.save()
                if obj.supersedes_id:
                    previous=Deliverable.objects.get(pk=obj.supersedes_id)
                    previous.status='superseded'
                    previous.save(update_fields=['status','updated_at'])
                audit(request,'Submitted service deliverable',obj)
                notify(request,locked.created_by,f'Deliverable ready: {obj.title}',reverse('service_project',args=[pk]))
                return redirect('service_project',pk=pk)
    return form_page(request,form,'Submit deliverable for approval',reverse('service_project',args=[pk]),'requests')


@workspace_required
def deliverable_review(request,pk):
    obj=get_object_or_404(Deliverable.objects.for_org(request.organisation).select_related('request'),pk=pk,request__created_by=request.user)
    form=DeliverableReviewForm(request.POST or None)
    if request.method=='POST' and form.is_valid():
        with transaction.atomic():
            ServiceRequest.objects.select_for_update().get(pk=obj.request_id)
            obj=Deliverable.objects.select_for_update().get(pk=pk)
            if obj.status!='submitted':
                messages.error(request,'This version has already been reviewed. Submit a new version to continue.')
            else:
                obj.status=form.cleaned_data['decision']
                obj.review_notes=form.cleaned_data['review_notes']
                obj.reviewed_at=timezone.now()
                obj.save(update_fields=['status','review_notes','reviewed_at','updated_at'])
                audit(request,f'Deliverable {obj.status}',obj)
                notify(request,obj.submitted_by,f'Deliverable reviewed: {obj.title}',reverse('service_project',args=[obj.request_id]))
        return redirect('service_project',pk=obj.request_id)
    return form_page(request,form,f'Review · {obj.title}',reverse('service_project',args=[obj.request_id]),'requests')


@workspace_required
def quote_revise(request,pk):
    operator(request)
    original=get_object_or_404(Quote.objects.for_org(request.organisation),pk=pk)
    instance=Quote(organisation=request.organisation,request=original.request,created_by=request.user,
        revision=original.revision+1,supersedes=original)
    form=QuoteForm(request.POST or None,instance=instance,initial={f:getattr(original,f) for f in ('description','amount','currency','valid_until')})
    if request.method=='POST' and form.is_valid():
        with transaction.atomic():
            parent=ServiceRequest.objects.select_for_update().get(pk=original.request_id)
            original=Quote.objects.select_for_update().get(pk=pk)
            if original.status=='accepted' or parent.quotes.filter(status='accepted').exists() or parent.status in ('done','cancelled') or Quote.objects.filter(supersedes=original).exists():
                messages.error(request,'This quotation cannot be revised. Accepted quotations remain unchanged.')
            else:
                revised=form.save()
                original.status='superseded'
                original.save(update_fields=['status','updated_at'])
                audit(request,'Issued quotation revision',revised)
                notify(request,parent.created_by,f'Revised quotation: {parent.title}',reverse('request_detail',args=[parent.pk]))
        return redirect('request_detail',pk=original.request_id)
    return form_page(request,form,f'Quotation revision {instance.revision}',reverse('request_detail',args=[original.request_id]),'requests')
