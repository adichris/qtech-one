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
from django.contrib.auth.decorators import login_required
from dqtech_apps.audit.models import AuditEvent
from dqtech_apps.organisations.access import membership_for
from dqtech_apps.organisations.forms import WorkspaceSetupForm
from dqtech_apps.organisations.models import Organisation


@login_required
def workspace_setup(request):
    """First sign-in for a platform superuser who is not yet in any organisation.

    Lets them create the organisation or join an existing one as owner. Requires the
    account password again because it grants workspace ownership.
    """
    if not request.user.is_superuser:
        raise PermissionDenied('Only platform administrators can set up a workspace.')
    if membership_for(request):
        return redirect('overview')
    form = WorkspaceSetupForm(request.POST or None, user=request.user)
    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        with transaction.atomic():
            if d['action'] == 'join':
                org = d['organisation']
                action = 'Platform administrator joined as owner'
            else:
                org = Organisation.objects.create(name=d['name'].strip(), slug=d['slug'])
                from dqtech_apps.integrations.models import ExternalPlatform
                for kind, name, description in [
                    ('shopping', 'DQTECH Shopping', 'Our separate shopping platform. Discover products and continue on the main platform.'),
                    ('legacy', 'DQTECH Legacy', 'Visit the dedicated Legacy system, developed and operated as a separate platform.')]:
                    ExternalPlatform.objects.get_or_create(organisation=org, kind=kind, defaults={'name': name, 'description': description})
                action = 'Platform administrator created organisation'
            membership, created = Membership.objects.get_or_create(user=request.user, organisation=org, defaults={'role': 'owner'})
            if not created:
                membership.role, membership.active = 'owner', True
                membership.save(update_fields=['role', 'active'])
            AuditEvent.objects.create(organisation=org, actor=request.user, action=action, object_ref=str(membership.pk))
        request.session['organisation_id'] = org.pk
        messages.success(request, f'You are now the owner of {org.name}.')
        return redirect('overview')
    return render(request, 'registration/workspace_setup.html', {'title': 'Set up your workspace', 'form': form,
                  'organisations': Organisation.objects.order_by('name')})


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
