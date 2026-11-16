from django.contrib import messages
from django.contrib.auth.models import User
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.shortcuts import get_object_or_404
from django.shortcuts import redirect
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.http import require_POST
from dqtech_apps.organisations.access import workspace_required
from dqtech_apps.organisations.access import require_manager
from dqtech_apps.organisations.models import Membership
from dqtech_apps.audit.models import AuditEvent
from django.contrib.auth import login
from django.core import signing
from django.urls import reverse
from dqtech_apps.accounts.models import Invitation
from dqtech_apps.accounts.forms import InviteForm
from dqtech_apps.accounts.forms import AcceptInviteForm
from dqtech_apps.accounts.forms import ProfileForm
from dqtech_apps.core.actions import audit
from dqtech_apps.core.actions import form_page


@workspace_required
def profile(request):
    form=ProfileForm(request.POST or None,instance=request.user)
    if request.method=='POST' and form.is_valid():
        form.save()
        messages.success(request,'Your profile has been updated.')
        return redirect('profile')
    from django_otp.plugins.otp_totp.models import TOTPDevice
    return form_page(request,form,'Your profile','/','',profile_page=True,mfa_enabled=TOTPDevice.objects.filter(user=request.user,confirmed=True).exists())


@workspace_required
def invite(request):
    require_manager(request)
    form=InviteForm(request.POST or None)
    if request.membership.role!='owner':
        form.fields['role'].choices=[('staff','Staff'),('member','Member')]
    link=None
    if request.method=='POST' and form.is_valid():
        with transaction.atomic():
            obj=form.save(commit=False)
            obj.email=obj.email.lower()
            obj.organisation,obj.invited_by=request.organisation,request.user
            obj.save()
            audit(request,'Created workspace invitation',obj)
        token=signing.dumps(str(obj.pk),salt='dqtech.invitation')
        link=request.build_absolute_uri(reverse('accept_invite',args=[token]))
    return render(request,'workspace/invitations.html',{'title':'Invite a colleague','form':form,'link':link,
        'invitations':Invitation.objects.for_org(request.organisation).order_by('-created_at')[:100]})


def accept_invite(request, token):
    try:
        pk=signing.loads(token,salt='dqtech.invitation',max_age=7*86400)
    except signing.BadSignature:
        return render(request,'registration/invitation.html',{'invalid':True},status=400)
    obj=get_object_or_404(Invitation.objects.select_related('organisation'),pk=pk,revoked=False,accepted_at__isnull=True)
    if request.user.is_authenticated and request.user.email.lower()!=obj.email.lower():
        raise PermissionDenied('Sign in with the account this invitation was addressed to.')
    from django.contrib.auth.models import User
    existing=User.objects.filter(email__iexact=obj.email).exists()
    form=AcceptInviteForm(request.POST or None)
    if request.method=='POST' and (request.user.is_authenticated or (not existing and form.is_valid())):
        with transaction.atomic():
            obj=get_object_or_404(Invitation.objects.select_for_update(),pk=pk,revoked=False,accepted_at__isnull=True)
            user=request.user if request.user.is_authenticated else form.save(commit=False)
            if not request.user.is_authenticated:
                if User.objects.filter(email__iexact=obj.email).exists():
                    raise PermissionDenied('An account exists. Sign in before accepting.')
                user.email=obj.email
                user.save()
            membership,created=Membership.objects.get_or_create(user=user,organisation=obj.organisation,defaults={'role':obj.role})
            # An invitation must not reinstate revoked memberships or change existing roles.
            if not created and not membership.active:
                raise PermissionDenied('Your membership has been disabled. Contact the organisation owner.')
            obj.accepted_at=timezone.now()
            obj.save(update_fields=['accepted_at','updated_at'])
            AuditEvent.objects.create(organisation=obj.organisation,actor=user,action='Accepted workspace invitation',object_ref=str(obj.pk))
        if not request.user.is_authenticated:
            login(request,user,backend='django.contrib.auth.backends.ModelBackend')
        request.session['organisation_id']=obj.organisation_id
        return redirect('overview')
    return render(request,'registration/invitation.html',{'title':'Join your workspace','invite':obj,'form':form,'existing':existing,'token':token})


@workspace_required
@require_POST
def revoke_invite(request, pk):
    require_manager(request)
    obj=get_object_or_404(Invitation.objects.for_org(request.organisation),pk=pk,accepted_at__isnull=True)
    if obj.role=='manager' and request.membership.role!='owner':
        raise PermissionDenied
    obj.revoked=True
    with transaction.atomic():
        obj.save(update_fields=['revoked','updated_at'])
        audit(request,'Revoked workspace invitation',obj)
    return redirect('invite')
