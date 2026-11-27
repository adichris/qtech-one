"""WiFi customer self-service: sign in with a code sent by SMS, then see usage, plan and payments."""
import hashlib
import hmac
import secrets
import time

from django import forms
from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.http import Http404, HttpResponse
from django.shortcuts import redirect
from django.views.decorators.cache import never_cache

from . import centipid
from .views import page

CODE_TTL = 10 * 60          # a code is valid for 10 minutes
CODE_ATTEMPTS = 5           # wrong guesses before the code is thrown away
SENDS_PER_PHONE = 3         # codes per number per 15 minutes
SEND_WINDOW = 15 * 60
SIGNED_IN_FOR = 30 * 60     # customer session length


class PhoneForm(forms.Form):
    phone = forms.CharField(label='Phone number on your WiFi account', max_length=20,
                            widget=forms.TextInput(attrs={'inputmode': 'tel', 'autocomplete': 'tel', 'placeholder': '024 000 0000'}))

    def clean_phone(self):
        if not centipid.phone_tail(self.cleaned_data['phone']) or len(centipid.digits(self.cleaned_data['phone'])) > 12:
            raise forms.ValidationError('Enter a valid Ghana phone number.')
        return self.cleaned_data['phone']


class CodeForm(forms.Form):
    code = forms.CharField(label='6-digit code', max_length=6, min_length=6,
                           widget=forms.TextInput(attrs={'inputmode': 'numeric', 'autocomplete': 'one-time-code', 'pattern': '[0-9]{6}'}))


def _hash(code):
    return hmac.new(settings.SECRET_KEY.encode(), code.encode(), hashlib.sha256).hexdigest()


def _otp_key(request):
    return f'wifi-otp:{request.session.session_key}'


def _signed_in(request):
    data = request.session.get('wifi_sub')
    if data and data.get('until', 0) > time.time():
        return data
    request.session.pop('wifi_sub', None)
    return None


def _mask(phone):
    tail = centipid.phone_tail(phone)
    return f'0{tail[:2]}• ••• {tail[-3:]}' if tail else ''


def _send_code(request, phone):
    """Always returns normally: the visitor must not learn whether a number has an account."""
    tail = centipid.phone_tail(phone)
    sends_key = f'wifi-otp-sends:{tail}'
    sends = cache.get(sends_key, 0)
    if sends >= SENDS_PER_PHONE:
        return 'limited'
    cache.set(sends_key, sends + 1, SEND_WINDOW)
    subscriber = centipid.find_subscriber(phone)
    if subscriber is None:
        return 'sent'
    sid = centipid.pick(subscriber, 'id', 'uuid')
    to = next((subscriber.get(k) for k in centipid.PHONE_KEYS if centipid.phone_tail(subscriber.get(k)) == tail), phone)
    code = f'{secrets.randbelow(10 ** 6):06d}'
    if not request.session.session_key:
        request.session.save()
    cache.set(_otp_key(request), {'hash': _hash(code), 'sid': sid, 'attempts': 0}, CODE_TTL)
    centipid.send_sms(to, f'{code} is your Digital Quotient WiFi code. It expires in 10 minutes. '
                          'Never share it — we will never call to ask for it.')
    return 'sent'


@never_cache
def wifi_account(request):
    ready = centipid.centipid_configured() and centipid.sms_configured()
    signed_in = _signed_in(request)
    context = {'nav': 'wifi', 'title': 'My WiFi account', 'ready': ready}

    if request.method == 'POST':
        action = request.POST.get('action')
        if action == 'signout':
            request.session.pop('wifi_sub', None)
            request.session.pop('wifi_phone', None)
            request.session.pop('wifi_payments', None)
            messages.success(request, 'You have signed out of your WiFi account.')
            return redirect('site_wifi_account')
        if not ready:
            return redirect('site_wifi_account')
        if action == 'send':
            form = PhoneForm(request.POST)
            if form.is_valid():
                try:
                    result = _send_code(request, form.cleaned_data['phone'])
                except centipid.CentipidError:
                    messages.error(request, 'We could not reach the WiFi system just now. Please try again in a few minutes.')
                    return redirect('site_wifi_account')
                if result == 'limited':
                    messages.error(request, 'Too many codes requested for this number. Wait 15 minutes and try again.')
                    return redirect('site_wifi_account')
                request.session['wifi_phone'] = _mask(form.cleaned_data['phone'])
                return redirect('site_wifi_account')
            context['phone_form'] = form
        elif action == 'verify':
            form = CodeForm(request.POST)
            pending = cache.get(_otp_key(request)) if request.session.session_key else None
            if form.is_valid() and pending:
                if hmac.compare_digest(pending['hash'], _hash(form.cleaned_data['code'])):
                    cache.delete(_otp_key(request))
                    request.session.cycle_key()
                    request.session['wifi_sub'] = {'id': pending['sid'], 'until': time.time() + SIGNED_IN_FOR}
                    request.session.pop('wifi_phone', None)
                    return redirect('site_wifi_account')
                pending['attempts'] += 1
                if pending['attempts'] >= CODE_ATTEMPTS:
                    cache.delete(_otp_key(request))
                    request.session.pop('wifi_phone', None)
                    messages.error(request, 'Too many wrong codes. Request a new one.')
                    return redirect('site_wifi_account')
                cache.set(_otp_key(request), pending, CODE_TTL)
            if form.is_valid():
                form.add_error('code', 'That code is wrong or has expired.')
            context['code_form'] = form
        elif action == 'restart':
            request.session.pop('wifi_phone', None)
            return redirect('site_wifi_account')

    if signed_in and ready:
        try:
            context['account'] = centipid.account_summary({'id': signed_in['id']})
            # Receipts may only be downloaded for payments we just showed this customer.
            request.session['wifi_payments'] = [str(p['id']) for p in context['account']['payments'] if p['id']]
        except centipid.CentipidError:
            context['account_error'] = True
        context['signed_in_until'] = signed_in['until']
    elif request.session.get('wifi_phone'):
        context.setdefault('code_form', CodeForm())
        context['masked_phone'] = request.session['wifi_phone']
    else:
        context.setdefault('phone_form', PhoneForm())
    return page(request, 'wifi_account.html', **context)


def _pdf(request, path, filename):
    try:
        data, ctype = centipid.centipid_file(path)
    except centipid.CentipidError:
        messages.error(request, 'That document is not available right now. Please try again shortly.')
        return redirect('site_wifi_account')
    response = HttpResponse(data, content_type=ctype)
    response['Content-Disposition'] = f'attachment; filename="{filename}"'
    response['Cache-Control'] = 'no-store'
    return response


@never_cache
def wifi_statement(request):
    signed_in = _signed_in(request)
    if not signed_in:
        return redirect('site_wifi_account')
    return _pdf(request, f"/users/{signed_in['id']}/statement.pdf", 'wifi-statement.pdf')


@never_cache
def wifi_receipt(request, payment_id):
    signed_in = _signed_in(request)
    if not signed_in:
        return redirect('site_wifi_account')
    if str(payment_id) not in request.session.get('wifi_payments', []):
        raise Http404
    return _pdf(request, f'/payments/{payment_id}/receipt/pdf', f'wifi-receipt-{payment_id}.pdf')
