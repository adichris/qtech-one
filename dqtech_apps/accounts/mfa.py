import secrets
from urllib.parse import urlencode
from urllib.parse import urlsplit
from urllib.parse import parse_qs
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import HttpResponse
from django.shortcuts import redirect
from django.shortcuts import render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST
from django_otp import login as otp_login
from django_otp import verify_token
from django_otp.plugins.otp_totp.models import TOTPDevice
from django_otp.plugins.otp_static.models import StaticDevice
from django_otp.plugins.otp_static.models import StaticToken


class MFAEnforcement:
    def __init__(self,get_response):
        self.get_response=get_response

    def __call__(self,request):
        if request.path in ('/health/','/ready/'):
            return self.get_response(request)
        if request.user.is_authenticated and not request.user.is_verified():
            exempt=request.path.startswith(('/accounts/mfa/','/accounts/logout/','/static/','/health/','/ready/'))
            if not exempt and TOTPDevice.objects.filter(user=request.user,confirmed=True).exists():
                return redirect(reverse('mfa_verify')+'?'+urlencode({'next':request.get_full_path()}))
        return self.get_response(request)


@login_required
def verify(request):
    devices=TOTPDevice.objects.filter(user=request.user,confirmed=True)
    if not devices.exists():
        return redirect('overview')
    if request.method=='POST':
        token=request.POST.get('token','').strip()
        device=None
        # Only try a single selected device, to preserve throttle and replay protection.
        selected=request.POST.get('device','totp')
        candidate=devices.first() if selected=='totp' else StaticDevice.objects.filter(user=request.user,name='Recovery codes',confirmed=True).first()
        if candidate:
            device=verify_token(request.user,candidate.persistent_id,token)
        if device:
            otp_login(request,device)
            target=request.POST.get('next','/')
            if not url_has_allowed_host_and_scheme(target,allowed_hosts={request.get_host()},require_https=request.is_secure()):
                target='/'
            return redirect(target)
        messages.error(request,'The code was not accepted. Check the code or wait before trying again.')
    response=render(request,'registration/mfa.html',{'title':'Verify your sign-in','next':request.GET.get('next','/')})
    response['Cache-Control']='no-store'
    return response


@login_required
def setup(request):
    if TOTPDevice.objects.filter(user=request.user,confirmed=True).exists():
        return redirect('profile')
    # Require a password again before exposing a new authenticator seed.
    unlocked=request.session.get('mfa_setup_unlocked')
    from django.utils import timezone
    now=int(timezone.now().timestamp())
    unlocked=unlocked and now-unlocked<600
    codes=None
    device=None
    if request.method=='POST' and request.POST.get('password'):
        if request.user.check_password(request.POST['password']):
            request.session['mfa_setup_unlocked']=now
            unlocked=True
        else:
            messages.error(request,'Your password was not accepted.')
    if unlocked:
        device=TOTPDevice.objects.filter(user=request.user,confirmed=False).first()
        if not device:
            device=TOTPDevice.objects.create(user=request.user,name='Authenticator',confirmed=False)
        if request.method=='POST' and request.POST.get('token'):
            with transaction.atomic():
                verified=verify_token(request.user,device.persistent_id,request.POST['token'].strip())
                if verified:
                    verified.confirmed=True
                    verified.save(update_fields=['confirmed'])
                    recovery,_=StaticDevice.objects.get_or_create(user=request.user,name='Recovery codes',defaults={'confirmed':True})
                    recovery.token_set.all().delete()
                    codes=[secrets.token_hex(8) for _ in range(8)]
                    for code in codes:
                        StaticToken.objects.create(device=recovery,token=code)
                    otp_login(request,verified)
                    request.session.pop('mfa_setup_unlocked',None)
                else:
                    messages.error(request,'The authenticator code was not accepted.')
    secret=parse_qs(urlsplit(device.config_url).query)['secret'][0] if device and not codes else None
    response=render(request,'registration/mfa_setup.html',{'title':'Protect your account','unlocked':unlocked,'secret':secret,'codes':codes})
    response['Cache-Control']='no-store'
    return response


@login_required
@require_POST
def disable(request):
    if not request.user.is_verified() or not request.user.check_password(request.POST.get('password','')):
        return HttpResponse('A verified session and your password are required.',status=403)
    with transaction.atomic():
        TOTPDevice.objects.filter(user=request.user).delete()
        StaticDevice.objects.filter(user=request.user,name='Recovery codes').delete()
    messages.success(request,'Two-factor authentication has been disabled.')
    return redirect('profile')
