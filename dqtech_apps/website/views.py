from django.conf import settings
from django.contrib import messages
from django.db import transaction
from django.db.models import Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST
from dqtech_apps.core.actions import audit
from dqtech_apps.notifications.email import send_after_commit
from dqtech_apps.notifications.models import Notification
from dqtech_apps.organisations.access import require_manager, workspace_required
from dqtech_apps.organisations.models import Membership, Organisation
from dqtech_apps.services.models import ServiceRequest
from .forms import EnquiryUpdateForm, WorkRequestForm
from .models import Programme, StaffProfile, WorkRequest


def site_organisation():
    """The organisation that receives public website enquiries."""
    slug = getattr(settings, 'DQTECH_SITE_ORGANISATION', '')
    qs = Organisation.objects.order_by('id')
    return (qs.filter(slug=slug).first() if slug else None) or qs.first()


SITE_NAV = [('home', 'Home', '/home/'), ('programmes', 'Programmes', '/programmes/'), ('courses', 'Academy', '/courses/'),
            ('events', 'Events', '/events/'), ('community', 'Community', '/community/'), ('people', 'People', '/people/'),
            ('about', 'About', '/about/')]


def page(request, template, **context):
    context.setdefault('nav', '')
    context.update(site_nav=SITE_NAV, contact_email=getattr(settings, 'DQTECH_CONTACT_EMAIL', ''))
    return render(request, f'website/{template}', context)


def root(request):
    """Visitors see the public website; signed-in people go to their workspace."""
    if request.user.is_authenticated:
        from workspace.shell import overview
        return overview(request)
    return home(request)


def home(request):
    programmes = Programme.objects.filter(published=True)
    return page(request, 'home.html', nav='home', title='Digital solutions, training and support',
                featured=programmes.filter(featured=True)[:6] or programmes[:6],
                staff=StaffProfile.objects.filter(published=True)[:4],
                programme_count=programmes.count(), kinds=WorkRequest.Kind.choices)


def about(request):
    return page(request, 'about.html', nav='about', title='About us',
                staff=StaffProfile.objects.filter(published=True))


def programmes(request):
    qs = Programme.objects.filter(published=True)
    category = request.GET.get('category', '')
    if category in Programme.Category.values:
        qs = qs.filter(category=category)
    return page(request, 'programmes.html', nav='programmes', title='Programmes & services',
                programmes=qs, categories=Programme.Category.choices, category=category)


def programme_detail(request, slug):
    obj = get_object_or_404(Programme, slug=slug, published=True)
    return page(request, 'programme_detail.html', nav='programmes', title=obj.title, programme=obj,
                staff=obj.staff.filter(published=True),
                related=Programme.objects.filter(published=True, category=obj.category).exclude(pk=obj.pk)[:3])


def people(request):
    return page(request, 'people.html', nav='people', title='Our people',
                staff=StaffProfile.objects.filter(published=True).prefetch_related('programmes'))


def person_detail(request, slug):
    obj = get_object_or_404(StaffProfile, slug=slug, published=True)
    return page(request, 'person_detail.html', nav='people', title=obj.name, person=obj,
                programmes=obj.programmes.filter(published=True))


def request_work(request):
    org = site_organisation()
    programme = Programme.objects.filter(published=True, slug=request.GET.get('programme', '')).first()
    staff = StaffProfile.objects.filter(published=True, accepts_requests=True, slug=request.GET.get('staff', '')).first()
    initial = {'kind': request.GET.get('type') or (programme.request_kind if programme else '')}
    if programme:
        initial['title'] = programme.title
    course_id = request.GET.get('course', '')
    if course_id:
        from dqtech_apps.academy.models import Course
        try:
            course = Course.objects.for_org(org).filter(pk=course_id, public=True, published=True, archived=False).first()
        except Exception:  # malformed UUID
            course = None
        if course:
            initial.update(kind='training', title=f'Place on course: {course.title}'[:180])
    form = WorkRequestForm(request.POST or None, initial=initial)
    if request.method == 'POST' and org is None:
        messages.error(request, 'Online requests are not available yet. Please email us instead.')
    elif request.method == 'POST' and form.is_valid():
        with transaction.atomic():
            obj = form.save(commit=False)
            obj.organisation, obj.programme, obj.preferred_staff = org, programme, staff
            obj.save()
            url = reverse('enquiry_detail', args=[obj.pk])
            managers = Membership.objects.filter(organisation=org, active=True, role__in=['owner', 'manager']).select_related('user')
            for m in managers:  # create() rather than bulk_create so email alerts fire
                Notification.objects.create(organisation=org, user=m.user, title=f'New website enquiry: {obj.title}'[:200], url=url)
            send_after_commit(org, [obj.email], f'We received your request · {obj.reference}', 'enquiry_received', {'enquiry': obj})
            if staff and staff.user_id and not any(m.user_id == staff.user_id for m in managers):
                Notification.objects.create(organisation=org, user=staff.user, title=f'New website enquiry for you: {obj.title}'[:200], url=url)
        request.session['last_enquiry'] = obj.reference
        return redirect('site_request_done')
    return page(request, 'request.html', nav='request', title='Request work', form=form, programme=programme, staff=staff)


def request_done(request):
    reference = request.session.get('last_enquiry')
    if not reference:
        return redirect('site_request')
    return page(request, 'request_done.html', nav='request', title='Request received', reference=reference)


# ---- Workspace inbox (owners and managers) ----

@workspace_required
def enquiries(request):
    require_manager(request)
    qs = WorkRequest.objects.for_org(request.organisation).select_related('programme', 'preferred_staff')
    status, q = request.GET.get('status', ''), request.GET.get('q', '').strip()[:200]
    if status:
        qs = qs.filter(status=status)
    if q:
        qs = qs.filter(Q(title__icontains=q) | Q(name__icontains=q) | Q(email__icontains=q) | Q(reference__iexact=q) | Q(company__icontains=q))
    return render(request, 'website/enquiries.html', {'active': 'enquiries', 'title': 'Website enquiries', 'rows': qs[:200],
                  'statuses': WorkRequest.Status.choices, 'new_count': WorkRequest.objects.for_org(request.organisation).filter(status='new').count()})


@workspace_required
def enquiry_detail(request, pk):
    require_manager(request)
    obj = get_object_or_404(WorkRequest.objects.for_org(request.organisation), pk=pk)
    form = EnquiryUpdateForm(request.POST or None, instance=obj)
    if request.method == 'POST' and form.is_valid():
        form.save()
        audit(request, 'Updated website enquiry', obj)
        messages.success(request, 'Enquiry updated.')
        return redirect('enquiry_detail', pk=obj.pk)
    return render(request, 'website/enquiry_detail.html', {'active': 'enquiries', 'title': obj.title, 'obj': obj, 'form': form})


@workspace_required
@require_POST
def enquiry_convert(request, pk):
    require_manager(request)
    with transaction.atomic():
        obj = get_object_or_404(WorkRequest.objects.for_org(request.organisation).select_for_update(), pk=pk)
        if obj.service_request_id:
            messages.info(request, 'This enquiry already has a service request.')
            return redirect('request_detail', pk=obj.service_request_id)
        contact = '\n'.join(filter(None, [f'Contact: {obj.name} <{obj.email}>', obj.phone and f'Phone: {obj.phone}',
                                          obj.company and f'Organisation: {obj.company}', f'Budget: {obj.get_budget_display()}',
                                          f'Timeline: {obj.get_timeline_display()}', obj.programme and f'Programme: {obj.programme.title}',
                                          obj.preferred_staff and f'Preferred staff: {obj.preferred_staff.name}']))
        service_request = ServiceRequest.objects.create(
            organisation=request.organisation, created_by=request.user, title=obj.title[:180],
            service=WorkRequest.SERVICE_MAP.get(obj.kind, 'institution'),
            description=f'{obj.details}\n\n— Website enquiry {obj.reference} ({obj.get_kind_display()})\n{contact}',
            assigned_to=obj.preferred_staff.user if obj.preferred_staff and obj.preferred_staff.user_id else None)
        obj.service_request, obj.status = service_request, WorkRequest.Status.CONVERTED
        obj.save(update_fields=['service_request', 'status', 'updated_at'])
        audit(request, f'Converted website enquiry {obj.reference}', service_request)
    messages.success(request, f'Service request created from {obj.reference}.')
    return redirect('request_detail', pk=service_request.pk)


# ---- Public listings of workspace content (opt-in via each item's "public" flag) ----

def public_courses(request):
    from django.db.models import Count
    from dqtech_apps.academy.models import Course
    qs = Course.objects.for_org(site_organisation()).filter(public=True, published=True, archived=False)
    category = request.GET.get('category', '')
    categories = sorted(set(qs.values_list('category', flat=True)))
    if category:
        qs = qs.filter(category=category)
    qs = qs.annotate(enrolled=Count('enrollments', distinct=True), lesson_total=Count('lessons', distinct=True)).order_by('start_date')
    return page(request, 'courses.html', nav='courses', title='Academy courses', courses=qs, categories=categories, category=category)


def public_course(request, pk):
    from dqtech_apps.academy.models import Course
    obj = get_object_or_404(Course.objects.for_org(site_organisation()), pk=pk, public=True, published=True, archived=False)
    lessons = obj.lessons.filter(published=True).order_by('position')
    seats = max(obj.capacity - obj.enrollments.count(), 0)
    return page(request, 'course_detail.html', nav='courses', title=obj.title, course=obj, lessons=lessons, seats=seats)


def public_events(request):
    from django.db.models import Count
    from django.utils import timezone
    from dqtech_apps.classrooms.models import ClassroomSession
    qs = (ClassroomSession.objects.for_org(site_organisation()).filter(public=True, cancelled=False, ends_at__gte=timezone.now())
          .annotate(booked=Count('bookings')).order_by('starts_at')[:50])
    for s in qs:
        s.seats_left = max(s.capacity - s.booked, 0)
    return page(request, 'events.html', nav='events', title='Classroom sessions & events', sessions=qs)


def public_community(request):
    from django.db.models import Count
    from dqtech_apps.study.models import StudyGroup
    qs = StudyGroup.objects.for_org(site_organisation()).filter(public=True, archived=False).annotate(member_total=Count('members'))
    return page(request, 'community.html', nav='community', title='Study Alliance', groups=qs)


def public_prices(request):
    from dqtech_apps.directory.models import PriceListing
    qs = PriceListing.objects.for_org(site_organisation()).filter(public=True, archived=False)
    q, category = request.GET.get('q', '').strip()[:120], request.GET.get('category', '')
    categories = sorted(set(qs.values_list('category', flat=True)))
    if q:
        qs = qs.filter(Q(product__icontains=q) | Q(vendor__icontains=q))
    if category:
        qs = qs.filter(category=category)
    return page(request, 'prices.html', nav='prices', title='Electronics price directory', listings=qs.order_by('category', 'product')[:200],
                categories=categories, category=category, q=q)
