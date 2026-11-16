from functools import wraps
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from .models import Membership


def membership_for(request):
    memberships = Membership.objects.filter(user=request.user, active=True).select_related('organisation')
    selected = request.session.get('organisation_id')
    return memberships.filter(organisation_id=selected).first() if selected else memberships.order_by('id').first()


def workspace_required(view):
    @login_required
    @wraps(view)
    def wrapped(request, *args, **kwargs):
        request.membership = membership_for(request)
        if request.membership is None:
            raise PermissionDenied('No active organisation membership. Contact your administrator.')
        request.organisation = request.membership.organisation
        return view(request, *args, **kwargs)
    return wrapped


def is_operator(request):
    return request.membership.role in ('owner', 'manager', 'staff')


def require_manager(request):
    if request.membership.role not in ('owner', 'manager'):
        raise PermissionDenied('This action requires an owner or manager.')
