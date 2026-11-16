from django.contrib import messages
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_POST
from dqtech_apps.organisations.access import workspace_required
from dqtech_apps.organisations.access import is_operator
from dqtech_apps.organisations.access import require_manager
from dqtech_apps.academy.models import Course
from dqtech_apps.academy.models import Enrollment
from dqtech_apps.study.models import StudyGroup
from dqtech_apps.classrooms.models import ClassroomSession
from dqtech_apps.classrooms.models import Booking
from dqtech_apps.directory.models import PriceListing
from dqtech_apps.audit.models import AuditEvent
from dqtech_apps.academy.forms import CourseForm
from dqtech_apps.study.forms import StudyForm
from dqtech_apps.classrooms.forms import SessionForm
from dqtech_apps.directory.forms import ListingForm
from django.http import Http404
from django.urls import reverse
from dqtech_apps.directory.models import PriceObservation
from dqtech_apps.core.actions import audit
from dqtech_apps.core.actions import visible_requests
from dqtech_apps.core.actions import notify
from dqtech_apps.core.actions import form_page
from dqtech_apps.website.models import WorkRequest


@workspace_required
def overview(request):
    org = request.organisation
    requests = visible_requests(request)
    return render(request, 'workspace/overview.html', {
        'active': 'overview', 'title': 'Your workspace, connected.',
        'request_count': requests.exclude(status__in=['done', 'cancelled']).count(),
        'enrollment_count': Enrollment.objects.for_org(org).filter(user=request.user).count(),
        'group_count': StudyGroup.objects.for_org(org).filter(members=request.user).count(),
        'booking_count': Booking.objects.for_org(org).filter(user=request.user, session__ends_at__gte=timezone.now(), session__cancelled=False).count(),
        'recent_requests': requests[:5],
        'sessions': ClassroomSession.objects.for_org(org).filter(ends_at__gte=timezone.now(), cancelled=False)[:3],
        'new_enquiries': WorkRequest.objects.for_org(org).filter(status='new').count() if request.membership.role in ('owner', 'manager') else 0,
        'events': AuditEvent.objects.for_org(org).filter(**({} if is_operator(request) else {'actor': request.user})).select_related('actor')[:5],
    })


@workspace_required
def search(request):
    q = request.GET.get('q', '').strip()[:200]
    org = request.organisation
    return render(request, 'workspace/search.html', {'title': 'Search your workspace', 'q': q,
        'requests': visible_requests(request).filter(title__icontains=q)[:20] if q else [],
        'courses': Course.objects.for_org(org).filter(published=True, archived=False, title__icontains=q)[:20] if q else [],
        'groups': StudyGroup.objects.for_org(org).filter(archived=False, title__icontains=q)[:20] if q else [],
        'prices': PriceListing.objects.for_org(org).filter(archived=False, product__icontains=q)[:20] if q else []})


@workspace_required
def content_create(request, kind):
    require_manager(request)
    config = {'course': (CourseForm, 'New course', 'academy'), 'group': (StudyForm, 'New study group', 'study'),
              'session': (SessionForm, 'New classroom session', 'classroom'), 'listing': (ListingForm, 'New price listing', 'directory')}
    if kind not in config:
        return HttpResponse(status=404)
    form_class, title, target = config[kind]
    form = form_class(request.POST or None,**({'organisation':request.organisation} if kind=='course' else {}))
    if request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            obj = form.save(commit=False)
            obj.organisation = request.organisation
            obj.save()
            audit(request, f'Created {kind}', obj)
            if kind == 'listing':
                from workspace.models import PriceObservation
                PriceObservation.objects.create(organisation=request.organisation, listing=obj, price=obj.price, observed_at=obj.observed_at)
        messages.success(request, f'{title[4:]} created.')
        return redirect(target)
    return render(request, 'workspace/form.html', {'title': title, 'form': form, 'active': target, 'back': f'/{target}/'})


@workspace_required
def content_edit(request, kind, pk):
    if kind!='course':
        require_manager(request)
    config={'course':(Course,CourseForm,'academy'),'group':(StudyGroup,StudyForm,'study'),
            'session':(ClassroomSession,SessionForm,'classroom'),'listing':(PriceListing,ListingForm,'directory')}
    if kind not in config:
        raise Http404
    model,form_class,target=config[kind]
    obj=get_object_or_404(model.objects.for_org(request.organisation),pk=pk)
    if kind=='course':
        from dqtech_apps.academy.permissions import require_teacher
        require_teacher(request,obj)
    form=form_class(request.POST or None,instance=obj,**({'organisation':request.organisation} if kind=='course' else {}))
    if kind=='course' and request.membership.role=='staff':
        form.fields.pop('lead_instructor')
    if request.method=='POST' and form.is_valid():
        with transaction.atomic():
            locked=model.objects.select_for_update().get(pk=pk)
            if kind=='session' and form.cleaned_data['capacity']<locked.bookings.count():
                form.add_error('capacity','Capacity cannot be below the number of existing reservations.')
            elif kind=='course' and form.cleaned_data['capacity']<locked.enrollments.count():
                form.add_error('capacity','Capacity cannot be below the number of existing enrolments.')
            elif kind=='session' and locked.bookings.exists() and any(form.cleaned_data[f]!=getattr(locked,f) for f in ('starts_at','ends_at')):
                form.add_error(None,'Cancel and replace sessions with reservations when changing their times.')
            else:
                saved=form.save()
                if kind=='listing':
                    PriceObservation.objects.create(organisation=request.organisation,listing=saved,price=saved.price,observed_at=saved.observed_at)
                audit(request,f'Updated {kind}',saved)
                return redirect(target)
    return form_page(request,form,f'Edit {kind}',reverse(target),target)


@workspace_required
@require_POST
def archive_content(request, kind, pk):
    require_manager(request)
    config={'course':(Course,'academy','archived'),'group':(StudyGroup,'study','archived'),
            'session':(ClassroomSession,'classroom','cancelled'),'listing':(PriceListing,'directory','archived')}
    if kind not in config:
        raise Http404
    model,target,field=config[kind]
    with transaction.atomic():
        obj=get_object_or_404(model.objects.for_org(request.organisation).select_for_update(),pk=pk)
        setattr(obj,field,True)
        obj.save(update_fields=[field,'updated_at'])
        if kind=='session':
            for booking in obj.bookings.select_related('user'):
                notify(request,booking.user,f'Session cancelled: {obj.title}','/classroom/')
        audit(request,f'Archived {kind}',obj)
    messages.success(request,'Content archived.' if kind!='session' else 'Session cancelled; reservation holders have been notified.')
    return redirect(target)
