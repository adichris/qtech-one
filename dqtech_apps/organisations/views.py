from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.views.decorators.http import require_POST
from dqtech_apps.organisations.access import workspace_required
from dqtech_apps.organisations.access import require_manager
from dqtech_apps.organisations.models import Membership
from dqtech_apps.core.actions import audit


@workspace_required
def team(request):
    require_manager(request)
    members = Membership.objects.filter(organisation=request.organisation).select_related('user')
    return render(request, 'workspace/team.html', {'active': 'team', 'title': 'People & access', 'team': members, 'roles': Membership.Role.choices})


@workspace_required
@require_POST
def member_role(request, pk):
    require_manager(request)
    if request.membership.role != 'owner':
        raise PermissionDenied('Only owners may change roles.')
    with transaction.atomic():
        # Lock the organisation row to serialize ownership changes.
        type(request.organisation).objects.select_for_update().get(pk=request.organisation.pk)
        member = get_object_or_404(Membership, pk=pk, organisation=request.organisation)
        role = request.POST.get('role')
        if role not in Membership.Role.values:
            return HttpResponse('Invalid role', status=400)
        if member.role == 'owner' and role != 'owner' and not Membership.objects.filter(organisation=request.organisation, role='owner', active=True).exclude(pk=pk).exists():
            messages.error(request, 'An organisation must keep at least one active owner.')
        else:
            member.role = role
            member.save(update_fields=['role'])
            audit(request, f'Changed membership role to {role}', member)
            messages.success(request, 'Role updated.')
    return redirect('team')


@workspace_required
@require_POST
def switch_org(request):
    selected = request.POST.get('organisation_id', '')
    if not selected.isdecimal():
        return HttpResponse('Invalid organisation', status=400)
    obj = get_object_or_404(Membership, user=request.user, active=True, organisation_id=selected)
    request.session['organisation_id'] = obj.organisation_id
    return redirect('overview')


@workspace_required
@require_POST
def member_active(request, pk):
    if request.membership.role!='owner':
        raise PermissionDenied('Only owners can suspend or restore membership.')
    with transaction.atomic():
        type(request.organisation).objects.select_for_update().get(pk=request.organisation.pk)
        member=get_object_or_404(Membership,pk=pk,organisation=request.organisation)
        if member.user_id==request.user.pk:
            messages.error(request,'You cannot suspend your own membership.')
        elif member.active and member.role=='owner' and not Membership.objects.filter(organisation=request.organisation,role='owner',active=True).exclude(pk=pk).exists():
            messages.error(request,'Keep at least one active owner.')
        else:
            member.active=not member.active
            member.save(update_fields=['active'])
            audit(request,'Restored membership' if member.active else 'Suspended membership',member)
    return redirect('team')
