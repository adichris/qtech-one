import base64
import hashlib
import ipaddress
import smtplib
import socket
from urllib.parse import urlsplit
from cryptography.fernet import Fernet
from django import forms
from django.conf import settings
from django.contrib import messages
from django.contrib.auth.forms import PasswordResetForm
from django.core.exceptions import PermissionDenied
from django.core.exceptions import ImproperlyConfigured
from django.core.mail import EmailMultiAlternatives
from django.core.mail.backends.smtp import EmailBackend
from django.db import transaction
from django.shortcuts import render
from django.shortcuts import redirect
from django.template import loader
from dqtech_apps.organisations.access import workspace_required
from dqtech_apps.integrations.models import IntegrationSettings
from dqtech_apps.integrations.models import ExternalPlatform
from dqtech_apps.organisations.models import Membership
from dqtech_apps.core.actions import audit


def encryption_ready():
    if not settings.INTEGRATION_ENCRYPTION_KEY:
        return settings.DEBUG
    try:
        Fernet(settings.INTEGRATION_ENCRYPTION_KEY.encode())
        return True
    except (ValueError,TypeError):
        return False


def cipher():
    key=settings.INTEGRATION_ENCRYPTION_KEY
    if not key:
        if not settings.DEBUG:
            raise ImproperlyConfigured('Set DQTECH_INTEGRATION_ENCRYPTION_KEY before saving connection credentials.')
        # Development only. Production uses a separate deployment-managed Fernet key.
        key=base64.urlsafe_b64encode(hashlib.sha256(('dqtech-integrations:'+settings.SECRET_KEY).encode()).digest()).decode()
    return Fernet(key.encode())


def encrypt(value):
    return cipher().encrypt(value.encode()).decode() if value else ''


def decrypt(value):
    return cipher().decrypt(value.encode()).decode() if value else ''


def hostname(value):
    value=value.strip().rstrip('.').lower()
    try:
        value=value.encode('idna').decode('ascii')
    except UnicodeError:
        raise forms.ValidationError('Enter a valid public hostname.')
    import re
    if len(value)>253 or not re.fullmatch(r'(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?',value):
        raise forms.ValidationError('Use a full public hostname, without a scheme, port or path.')
    try:
        ipaddress.ip_address(value)
    except ValueError:
        if value.endswith(('.localhost','.local','.internal')):
            raise forms.ValidationError('Use a public hostname.')
        return value
    raise forms.ValidationError('Use a public hostname rather than an IP address.')


def https_url(value):
    if not value:
        return value
    try:
        parsed=urlsplit(value)
        if parsed.scheme!='https' or parsed.username or parsed.password or parsed.port not in (None,443):
            raise ValueError
        hostname(parsed.hostname or '')
    except (ValueError,forms.ValidationError):
        raise forms.ValidationError('Use a public HTTPS URL without credentials or a custom port.')
    return value


class ConnectionForm(forms.ModelForm):
    shopping_url=forms.URLField(required=False,label='Shopping platform URL')
    legacy_url=forms.URLField(required=False,label='Legacy platform URL')
    shopping_referral_parameter=forms.RegexField(regex=r'^[A-Za-z][A-Za-z0-9_]*$',max_length=60,required=False,label='Shopping referral query parameter (optional)')
    shopping_referral_value=forms.CharField(max_length=160,required=False,label='Shopping referral code (optional)')
    smtp_password=forms.CharField(required=False,widget=forms.PasswordInput(render_value=False),label='SMTP password (blank keeps the current password)')
    clear_smtp_password=forms.BooleanField(required=False,label='Remove the saved SMTP password')
    wifi_api_key=forms.CharField(required=False,widget=forms.PasswordInput(render_value=False),label='WiFi API key (blank keeps the current key)')
    clear_wifi_api_key=forms.BooleanField(required=False,label='Remove the saved WiFi API key')
    confirm_password=forms.CharField(widget=forms.PasswordInput(render_value=False),label='Your password to save these settings')

    class Meta:
        model=IntegrationSettings
        fields=['smtp_enabled','smtp_host','smtp_port','smtp_security','smtp_username','smtp_from_email',
                'price_source_hosts','wifi_provider','wifi_controller_url','wifi_site_id',
                'hosting_provider','public_url','hosting_notes']
        widgets={'price_source_hosts':forms.Textarea(attrs={'rows':3,'placeholder':'shop.example.com\nvendor.example.com'}),
                 'hosting_notes':forms.Textarea(attrs={'rows':3})}
        labels={'price_source_hosts':'Approved price-source hostnames (one per line)',
                'public_url':'Intended public application URL','hosting_notes':'Deployment notes (do not include secrets)'}

    def __init__(self,*args,user,**kwargs):
        super().__init__(*args,**kwargs)
        self.user=user
        self.sections=[('Connected platforms',[self['shopping_url'],self['legacy_url'],self['shopping_referral_parameter'],self['shopping_referral_value']]),
            ('Outgoing email',[self[name] for name in ('smtp_enabled','smtp_host','smtp_port','smtp_security','smtp_username','smtp_password','clear_smtp_password','smtp_from_email')]),
            ('Price directory',[self['price_source_hosts']]),
            ('WiFi connection details',[self[name] for name in ('wifi_provider','wifi_controller_url','wifi_site_id','wifi_api_key','clear_wifi_api_key')]),
            ('Hosting details',[self[name] for name in ('hosting_provider','public_url','hosting_notes')])]

    def clean(self):
        data=super().clean()
        if not self.user.check_password(data.get('confirm_password','')):
            self.add_error('confirm_password','Your password was not accepted.')
        for field in ('shopping_url','legacy_url','wifi_controller_url','public_url'):
            if field in data:
                try:
                    data[field]=https_url(data[field])
                except forms.ValidationError as error:
                    self.add_error(field,error)
        if data.get('smtp_host'):
            try:
                data['smtp_host']=hostname(data['smtp_host'])
            except forms.ValidationError as error:
                self.add_error('smtp_host',error)
        if data.get('smtp_port') not in (25,465,587,2525):
            self.add_error('smtp_port','Choose port 25, 465, 587 or 2525.')
        if data.get('smtp_enabled') and (not data.get('smtp_host') or not data.get('smtp_from_email')):
            self.add_error(None,'SMTP needs a hostname and sender address before it can be enabled.')
        hosts=[]
        for item in data.get('price_source_hosts','').replace(',','\n').splitlines():
            if item.strip():
                try:
                    hosts.append(hostname(item))
                except forms.ValidationError as error:
                    self.add_error('price_source_hosts',error)
        data['price_source_hosts']='\n'.join(dict.fromkeys(hosts))
        for field in ('smtp_password','wifi_api_key'):
            if data.get(field) and not encryption_ready():
                self.add_error(field,'The server encryption key must be configured before saving credentials.')
        if bool(data.get('shopping_referral_parameter'))!=bool(data.get('shopping_referral_value')):
            self.add_error('shopping_referral_parameter','Supply both a parameter name and referral code, or leave both blank.')
        return data


def public_socket(host,port,timeout):
    addresses=list(dict.fromkeys(info[4][0] for info in socket.getaddrinfo(host,port,type=socket.SOCK_STREAM)))
    if not addresses or any(not ipaddress.ip_address(address).is_global for address in addresses):
        raise ValueError('Email connections must resolve to public internet addresses.')
    return socket.create_connection((addresses[0],port),timeout)


class PublicSMTP(smtplib.SMTP):
    def _get_socket(self,host,port,timeout):
        return public_socket(host,port,timeout)


class PublicSMTPSSL(smtplib.SMTP_SSL):
    def _get_socket(self,host,port,timeout):
        sock=public_socket(host,port,timeout)
        try:
            return self.context.wrap_socket(sock,server_hostname=host)
        except Exception:
            sock.close()
            raise


class OrgSMTPBackend(EmailBackend):
    @property
    def connection_class(self):
        return PublicSMTPSSL if self.use_ssl else PublicSMTP


def org_email_connection(config):
    return OrgSMTPBackend(host=config.smtp_host,port=config.smtp_port,username=config.smtp_username,
        password=decrypt(config.smtp_password_ciphertext),use_tls=config.smtp_security=='starttls',
        use_ssl=config.smtp_security=='ssl',timeout=15,fail_silently=False)


class ConfiguredPasswordResetForm(PasswordResetForm):
    def send_mail(self,subject_template_name,email_template_name,context,from_email,to_email,html_email_template_name=None):
        # An unauthenticated reset has no selected workspace. Use the first active
        # membership's email configuration, deterministically; never a submitted org id.
        membership=Membership.objects.filter(user=context['user'],active=True).order_by('pk').first()
        config=IntegrationSettings.objects.filter(organisation_id=membership.organisation_id,smtp_enabled=True).first() if membership else None
        if not config:
            return super().send_mail(subject_template_name,email_template_name,context,from_email,to_email,html_email_template_name)
        subject=''.join(loader.render_to_string(subject_template_name,context).splitlines())
        body=loader.render_to_string(email_template_name,context)
        try:
            message=EmailMultiAlternatives(subject,body,config.smtp_from_email,[to_email],connection=org_email_connection(config))
            if html_email_template_name:
                message.attach_alternative(loader.render_to_string(html_email_template_name,context),'text/html')
            message.send()
        except Exception:
            # Keep the reset response non-enumerating even if the connection or
            # encryption key is misconfigured. Never log credentials or tokens.
            import logging
            logging.getLogger(__name__).error('Organisation password-reset delivery failed (organisation %s).',config.organisation_id)


@workspace_required
def connections(request):
    if request.membership.role!='owner':
        raise PermissionDenied('Only organisation owners can manage connection settings.')
    existing=IntegrationSettings.objects.for_org(request.organisation).first()
    config=existing or IntegrationSettings(organisation=request.organisation)
    platforms={p.kind:p for p in ExternalPlatform.objects.for_org(request.organisation)}
    initial={f'{kind}_url':platforms[kind].url if kind in platforms else '' for kind in ('shopping','legacy')}
    initial['shopping_referral_parameter']=platforms['shopping'].referral_parameter if 'shopping' in platforms else ''
    initial['shopping_referral_value']=platforms['shopping'].referral_value if 'shopping' in platforms else ''
    form=ConnectionForm(request.POST or None,instance=config,user=request.user,initial=initial)
    if request.method=='POST' and form.is_valid():
        with transaction.atomic():
            # Serialize saves across owners. Merge credential updates with the latest
            # stored record so blank fields never overwrite another owner's new secret.
            type(request.organisation).objects.select_for_update().get(pk=request.organisation.pk)
            current=IntegrationSettings.objects.for_org(request.organisation).first()
            saved=current or IntegrationSettings(organisation=request.organisation)
            for name in form.Meta.fields:
                setattr(saved,name,form.cleaned_data[name])
            for name in ('smtp_password','wifi_api_key'):
                stored=f'{name}_ciphertext'
                value=getattr(current,stored,'') if current else ''
                if form.cleaned_data[f'clear_{name}']:
                    value=''
                if form.cleaned_data[name]:
                    value=encrypt(form.cleaned_data[name])
                setattr(saved,stored,value)
            saved.save()
            for kind,name in [('shopping','DQTECH Shopping'),('legacy','DQTECH Legacy')]:
                ExternalPlatform.objects.update_or_create(organisation=request.organisation,kind=kind,
                    defaults={'url':form.cleaned_data[f'{kind}_url'],
                              'name':platforms[kind].name if kind in platforms else name,
                              'description':platforms[kind].description if kind in platforms else 'A separate DQTECH platform.'})
                if kind=='shopping':
                    platform=ExternalPlatform.objects.get(organisation=request.organisation,kind=kind)
                    platform.referral_parameter=form.cleaned_data['shopping_referral_parameter']
                    platform.referral_value=form.cleaned_data['shopping_referral_value']
                    platform.save(update_fields=['referral_parameter','referral_value','updated_at'])
            audit(request,'Updated integration settings',saved)
        messages.success(request,'Settings saved. Platform links and approved price hosts take effect immediately; enabled SMTP is used for account recovery. WiFi and hosting details are saved for setup.')
        return redirect('connection_settings')
    status=[('Shopping',bool(initial['shopping_url']),'Platform link'),('Legacy',bool(initial['legacy_url']),'Platform link'),
        ('Email',bool(config.smtp_enabled),'Enabled for account recovery; delivery not tested' if config.smtp_enabled else 'Use server default'),
        ('Price sources',bool(config.price_source_hosts),'Approved hostnames; add source pages in the directory'),
        ('WiFi',bool(config.wifi_controller_url),'Details only · controller adapter required'),
        ('Hosting',bool(config.public_url),'Details only · DNS and deployment required')]
    response=render(request,'workspace/connections.html',{'title':'Settings & connections','active':'settings','form':form,
        'config':config,'connection_status':status,'encryption_ready':encryption_ready()})
    response['Cache-Control']='private, no-store'
    return response
