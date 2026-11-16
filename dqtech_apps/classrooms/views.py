from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_POST
from dqtech_apps.organisations.access import workspace_required
from dqtech_apps.organisations.access import is_operator
from dqtech_apps.organisations.models import Membership
from dqtech_apps.classrooms.models import ClassroomSession
from dqtech_apps.classrooms.models import Booking
from dqtech_apps.core.actions import audit


@workspace_required
def classroom(request):
    return render(request, 'workspace/classroom.html', {'active': 'classroom', 'title': 'A space for your next idea.',
        'sessions': ClassroomSession.objects.for_org(request.organisation).filter(ends_at__gte=timezone.now(), cancelled=False),
        'booked': set(Booking.objects.for_org(request.organisation).filter(user=request.user).values_list('session_id', flat=True))})


@workspace_required
@require_POST
def book(request, pk):
    with transaction.atomic():
        Membership.objects.select_for_update().get(pk=request.membership.pk)
        obj = get_object_or_404(ClassroomSession.objects.for_org(request.organisation).select_for_update(), pk=pk, cancelled=False)
        existing = Booking.objects.filter(session=obj, user=request.user).first()
        if existing:
            existing.delete()
            audit(request, 'Cancelled classroom booking', obj)
            messages.success(request, 'Booking cancelled.')
        elif obj.starts_at <= timezone.now():
            messages.error(request, 'Booking has closed for this session.')
        elif obj.bookings.count() >= obj.capacity:
            messages.error(request, 'This session is fully booked.')
        elif Booking.objects.for_org(request.organisation).filter(user=request.user, session__starts_at__lt=obj.ends_at, session__ends_at__gt=obj.starts_at, session__cancelled=False).exists():
            messages.error(request, 'You already have a booking during this time.')
        else:
            Booking.objects.create(organisation=request.organisation, session=obj, user=request.user)
            audit(request, 'Booked classroom session', obj)
            messages.success(request, 'Your seat is reserved.')
    return redirect('classroom')


@workspace_required
def attendance(request, pk):
    if not is_operator(request):
        raise PermissionDenied
    session=get_object_or_404(ClassroomSession.objects.for_org(request.organisation),pk=pk)
    if request.method=='POST':
        with transaction.atomic():
            booking=get_object_or_404(Booking.objects.for_org(request.organisation),pk=request.POST.get('booking'),session=session)
            booking.attended=request.POST.get('attended')=='yes'
            booking.save(update_fields=['attended','updated_at'])
            audit(request,'Updated classroom attendance',booking)
        return redirect('attendance',pk=pk)
    return render(request,'workspace/attendance.html',{'title':f'Attendance · {session.title}','active':'classroom','session':session,'bookings':session.bookings.select_related('user')})
