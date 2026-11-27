"""Read-only bridge to Centipid Billing (WiFi subscribers) and Arkesel (SMS codes).

Centipid's REST API answers with the dashboard's page data ({component, props, ...}) and does not
document field names, so the readers below look through several likely keys. Run
`manage.py centipid_probe <phone>` with a real key to see the actual shape.

The Centipid key is a staff credential: it stays on the server and every view must scope data to the
one subscriber the visitor has proven they own.
"""
import hmac
import json
import logging
import re
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime

from django.conf import settings
from django.core.cache import cache
from django.utils.dateparse import parse_datetime, parse_date

log = logging.getLogger(__name__)


class CentipidError(Exception):
    pass


class PasswordUnavailable(CentipidError):
    pass


# ---------------------------------------------------------------- helpers
def digits(value):
    return re.sub(r'\D', '', str(value or ''))


def phone_tail(value):
    """Last nine digits — the Ghana subscriber number without 0 / 233."""
    d = digits(value)
    return d[-9:] if len(d) >= 9 else ''


def international(value):
    tail = phone_tail(value)
    return f'233{tail}' if tail else ''


def pick(record, *keys, default=None):
    if not isinstance(record, dict):
        return default
    for key in keys:
        if '.' in key:
            head, rest = key.split('.', 1)
            value = pick(record.get(head), rest)
        else:
            value = record.get(key)
        if value not in (None, '', []):
            return value
    return default


# Every Centipid dashboard response also carries the sidebar, branding, onboarding checklist and so on.
# Inertia names those in `sharedProps`; everything else in `props` is the page's own data.
SHARED_FALLBACK = {'errors', 'name', 'auth', 'sidebarOpen', 'locale', 'locale_switchable', 'translations', 'showShop',
                   'sidebarCounts', 'branding', 'onboarding', 'portal_user', 'platform_permissions', 'subscription_expiry'}
LIST_KEYS = ('contacts', 'users', 'subscribers', 'activeUsers', 'active_users', 'sessions', 'payments', 'items',
             'results', 'records', 'rows', 'data')
OBJECT_KEYS = ('contact', 'user', 'subscriber', 'customer')


def page_props(payload):
    """The page's own props, without the shared layout data."""
    if not isinstance(payload, dict):
        return {}
    if 'props' not in payload or not isinstance(payload['props'], dict):
        return payload
    shared = set(payload.get('sharedProps') or []) or SHARED_FALLBACK
    shared -= set((payload.get('scrollProps') or {}).keys())
    return {k: v for k, v in payload['props'].items() if k not in shared}


def _list_in(value):
    if isinstance(value, list):
        return value if value and all(isinstance(x, dict) for x in value) else None
    if isinstance(value, dict):
        for key in ('data', 'items', 'records', 'rows'):
            if isinstance(value.get(key), list):
                return [x for x in value[key] if isinstance(x, dict)]
    return None


def records(payload):
    """The page's main list of rows (subscribers, sessions, payments...)."""
    if isinstance(payload, list):
        return _list_in(payload) or []
    props = page_props(payload)
    preferred = list((payload.get('scrollProps') or {}).keys()) if isinstance(payload, dict) else []
    for key in preferred + [k for k in LIST_KEYS if k not in preferred]:
        if key in props:
            found = _list_in(props[key])
            if found is not None:
                return found
    for value in props.values():          # any other list of rows on the page
        found = _list_in(value)
        if found:
            return found
    return []


def record(payload, *keys):
    """The main object of a detail page (props.contact, props.user, ...)."""
    props = page_props(payload)
    for key in tuple(keys) + OBJECT_KEYS:
        inner = props.get(key)
        if isinstance(inner, dict):
            return inner.get('data') if isinstance(inner.get('data'), dict) else inner
    return props


def to_datetime(value):
    if not value:
        return None
    if isinstance(value, (int, float)):
        return datetime.fromtimestamp(value)
    text = str(value)
    return parse_datetime(text.replace(' ', 'T', 1)) or (parse_date(text[:10]) if len(text) >= 10 else None)


def to_bytes(value):
    """Numbers are bytes; strings like '2.5 GB' are parsed."""
    if value in (None, ''):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    m = re.match(r'^\s*([\d.,]+)\s*([KMGT]?i?B)?\s*$', str(value), re.I)
    if not m:
        return None
    number = float(m.group(1).replace(',', ''))
    unit = (m.group(2) or 'B').upper().replace('I', '')
    return number * 1024 ** 'BKMGT'.index(unit[0] if unit != 'B' else 'B')


def human_bytes(value):
    if value is None:
        return '—'
    for unit in ('B', 'KB', 'MB', 'GB', 'TB'):
        if value < 1000 or unit == 'TB':
            return f'{value:.0f} {unit}' if unit in ('B', 'KB') else f'{value:.2f} {unit}'
        value /= 1024


# ---------------------------------------------------------------- Centipid
def base_url():
    """Workspace address with a scheme: 'digitalquotient.centipidbilling.com' -> 'https://digitalquotient.centipidbilling.com'."""
    url = (getattr(settings, 'CENTIPID_BASE_URL', '') or '').strip().rstrip('/')
    if url and '://' not in url:
        url = 'https://' + url
    parts = urllib.parse.urlsplit(url)
    if url and (parts.scheme not in ('http', 'https') or not parts.netloc):
        raise CentipidError(f'CENTIPID_BASE_URL is not a valid address: {url!r}. '
                            'Use e.g. https://yourisp.centipidbilling.com')
    return url


def portal_url():
    """Centipid's subscriber self-service portal — reachable only from the WiFi network."""
    url = (getattr(settings, 'DQTECH_WIFI_PORTAL_URL', '') or '').strip()
    if url:
        return url if '://' in url else 'https://' + url
    try:
        return base_url()
    except CentipidError:
        return ''


def centipid_configured():
    return bool(getattr(settings, 'CENTIPID_BASE_URL', '') and getattr(settings, 'CENTIPID_API_KEY', ''))


def centipid_file(path):
    """Fetch a PDF (statement / receipt). Not cached. Returns (bytes, content_type)."""
    if not centipid_configured():
        raise CentipidError('Centipid is not configured.')
    req = urllib.request.Request(base_url() + path, headers={**request_headers(), 'Accept': 'application/pdf'})
    try:
        with urllib.request.urlopen(req, timeout=getattr(settings, 'CENTIPID_TIMEOUT', 10) * 3) as resp:
            ctype = resp.headers.get('Content-Type', '')
            data = resp.read(15 * 1024 * 1024)
    except (urllib.error.URLError, TimeoutError) as exc:
        log.warning('Centipid file %s failed: %s', path, exc)
        raise CentipidError('Centipid could not supply the file.') from exc
    if 'pdf' not in ctype.lower() and not data.startswith(b'%PDF'):
        raise CentipidError('Centipid did not return a PDF.')
    return data, 'application/pdf'


SECRET_KEYS = ('password', 'cleartext_password', 'radius_password', 'hotspot_password', 'pppoe_password', 'secret', 'value_password')


def scrub(value):
    """Remove password-like fields everywhere in a response."""
    if isinstance(value, dict):
        return {k: scrub(v) for k, v in value.items() if str(k).lower() not in SECRET_KEYS}
    if isinstance(value, list):
        return [scrub(v) for v in value]
    return value


HEADER_STYLES = {
    # Exactly what the docs' curl example sends.
    'curl': {'Accept': '*/*'},
    'json': {'Accept': 'application/json'},
    'ajax': {'Accept': 'application/json', 'X-Requested-With': 'XMLHttpRequest'},
}


def request_headers(style=None):
    style = style or getattr(settings, 'CENTIPID_HEADER_STYLE', 'curl')
    return {'Authorization': f'Bearer {settings.CENTIPID_API_KEY}', 'User-Agent': 'dqtech-one/1.0',
            **HEADER_STYLES.get(style, HEADER_STYLES['curl'])}


def diagnose(path, style):
    """One raw GET for the probe: (status, content_type, looks_like_json). Never raises."""
    req = urllib.request.Request(base_url() + path, headers=request_headers(style))
    try:
        with urllib.request.urlopen(req, timeout=getattr(settings, 'CENTIPID_TIMEOUT', 10)) as resp:
            body = resp.read(4096)
            return resp.status, resp.headers.get('Content-Type', ''), body.lstrip()[:1] in (b'{', b'[')
    except urllib.error.HTTPError as exc:
        return exc.code, exc.headers.get('Content-Type', '') if exc.headers else '', False
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        return f'error: {exc}', '', False


def centipid_get(path, params=None, cache_seconds=60, keep_secrets=False):
    """GET a Centipid page as JSON. Password fields are stripped unless keep_secrets, which also skips the cache."""
    if not centipid_configured():
        raise CentipidError('Centipid is not configured.')
    url = base_url() + path
    if params:
        url += '?' + urllib.parse.urlencode(params)
    cache_key = 'centipid:' + url
    cached = None if keep_secrets else cache.get(cache_key)
    if cached is not None:
        return cached
    req = urllib.request.Request(url, headers=request_headers())
    try:
        with urllib.request.urlopen(req, timeout=getattr(settings, 'CENTIPID_TIMEOUT', 10)) as resp:
            raw = resp.read().decode('utf-8')
        try:
            data = json.loads(raw or '{}')
        except ValueError as exc:
            log.warning('Centipid %s did not return JSON (got %r…)', path, raw[:60])
            raise CentipidError('Centipid returned a web page instead of data — check CENTIPID_HEADER_STYLE.') from exc
    except urllib.error.HTTPError as exc:
        log.warning('Centipid %s returned %s', path, exc.code)
        raise CentipidError(f'Centipid returned {exc.code}.') from exc
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        log.warning('Centipid %s failed: %s', path, exc)
        raise CentipidError('Centipid could not be reached.') from exc
    if keep_secrets:
        return data
    data = scrub(data)
    if cache_seconds:
        cache.set(cache_key, data, cache_seconds)
    return data


PHONE_KEYS = ('phone', 'phone_number', 'mobile', 'msisdn', 'contact', 'telephone', 'whatsapp')


def find_subscriber(phone):
    """Return the subscriber whose phone number matches, or None. Never guesses on a partial match."""
    tail = phone_tail(phone)
    if not tail:
        return None
    for term in (f'0{tail}', tail):
        rows = records(centipid_get('/users', {'search': term}))
        matches = [r for r in rows if any(phone_tail(r.get(k)) == tail for k in PHONE_KEYS)]
        if len(matches) == 1:
            return matches[0]
        if len(matches) > 1:
            # Several accounts on one number: prefer the active / latest one.
            return sorted(matches, key=lambda r: str(pick(r, 'expiry_date', 'expiration', 'expires_at', default='')))[-1]
    return None


def check_password(username, password):
    """Return the subscriber if username + WiFi password match Centipid, else None.

    Raises PasswordUnavailable when Centipid does not expose the password to this API key.
    """
    username = (username or '').strip()
    if not username or not password:
        return None
    rows = records(centipid_get('/users', {'search': username}))
    matches = [r for r in rows if str(pick(r, 'username', 'login', default='')).strip().lower() == username.lower()]
    if len(matches) != 1:
        hmac.compare_digest(password, 'x' * len(password))   # similar work whether or not the user exists
        return None
    sid = pick(matches[0], 'id', 'uuid')
    detail = record(centipid_get(f'/users/{sid}', keep_secrets=True), 'user', 'subscriber', 'customer')
    stored = next((detail.get(k) for k in SECRET_KEYS if detail.get(k) not in (None, '')), None)
    if stored is None:
        stored = next((matches[0].get(k) for k in SECRET_KEYS if matches[0].get(k) not in (None, '')), None)
    if stored is None:
        raise PasswordUnavailable('Centipid did not return a password field.')
    if hmac.compare_digest(str(stored).encode(), password.encode()):
        return scrub(matches[0])
    return None


def _session_row(row):
    down = to_bytes(pick(row, 'acctoutputoctets', 'download', 'downloaded', 'bytes_out', 'output_octets'))
    up = to_bytes(pick(row, 'acctinputoctets', 'upload', 'uploaded', 'bytes_in', 'input_octets'))
    total = to_bytes(pick(row, 'total', 'total_data', 'data_used', 'usage'))
    if total is None and (down is not None or up is not None):
        total = (down or 0) + (up or 0)
    return {
        'start': to_datetime(pick(row, 'acctstarttime', 'start_time', 'started_at', 'start', 'login_time', 'created_at')),
        'stop': to_datetime(pick(row, 'acctstoptime', 'stop_time', 'ended_at', 'stop', 'logout_time')),
        'download': down, 'upload': up, 'total': total,
        'ip': pick(row, 'framedipaddress', 'ip', 'ip_address'),
        'device': pick(row, 'callingstationid', 'mac', 'mac_address', 'device'),
    }


def _payment_row(row):
    amount = pick(row, 'amount', 'amount_paid', 'total')
    return {
        'id': pick(row, 'id'),
        'date': to_datetime(pick(row, 'created_at', 'date', 'paid_at', 'transaction_date')),
        'amount': amount,
        'plan': pick(row, 'package.name', 'package_name', 'plan', 'package', 'description'),
        'reference': pick(row, 'reference', 'transaction_id', 'trans_id', 'receipt', 'code'),
        'method': pick(row, 'method', 'channel', 'payment_method', 'gateway'),
    }


def account_summary(subscriber):
    """Everything the customer page shows. Each part degrades on its own if Centipid fails."""
    sid = pick(subscriber, 'id', 'uuid')
    detail, errors = subscriber, []
    try:
        detail = {**subscriber, **record(centipid_get(f'/users/{sid}'), 'user', 'subscriber', 'customer')}
    except CentipidError:
        errors.append('details')

    sessions = []
    try:
        sessions = [_session_row(r) for r in records(centipid_get(f'/users/{sid}/sessions'))][:200]
    except CentipidError:
        errors.append('sessions')

    online = False
    username = pick(detail, 'username', 'login')
    try:
        live = records(centipid_get('/active-users', {'search': username or international(pick(detail, *PHONE_KEYS))}, cache_seconds=30))
        online = any(str(pick(r, 'username', 'user.username', default='')) == str(username) or
                     str(pick(r, 'user_id', 'user.id', default='')) == str(sid) for r in live)
    except CentipidError:
        errors.append('live')

    payments = []
    try:
        tail = phone_tail(pick(detail, *PHONE_KEYS))
        rows = records(centipid_get('/payments', {'search': f'0{tail}'}))
        mine = [r for r in rows if str(pick(r, 'user_id', 'user.id', 'subscriber_id', default='')) == str(sid)
                or any(phone_tail(pick(r, k, f'user.{k}')) == tail for k in PHONE_KEYS)]
        payments = [_payment_row(r) for r in mine][:10]
    except CentipidError:
        errors.append('payments')

    used = to_bytes(pick(detail, 'data_used', 'total_data_used', 'usage', 'used_data', 'data_usage'))
    if used is None and sessions:
        used = sum(s['total'] or 0 for s in sessions) or None
    limit = to_bytes(pick(detail, 'data_limit', 'package.data_limit', 'quota', 'package.quota', 'bundle_size'))
    expiry = to_datetime(pick(detail, 'expiry_date', 'expiration', 'expires_at', 'expiry', 'expiry_time'))
    status = pick(detail, 'status', 'state', default='')
    daily, week_total = usage_by_day(sessions)
    devices = {}
    for s in sessions:
        if s['device']:
            seen = devices.setdefault(s['device'], s['start'])
            if s['start'] and (not seen or s['start'] > seen):
                devices[s['device']] = s['start']
    return {
        'daily': daily, 'week_total': week_total,
        'devices': [{'device': mask_device(d), 'last': last} for d, last in list(devices.items())[:6]],
        'name': pick(detail, 'fullname', 'full_name', 'name', 'first_name', default='WiFi customer'),
        'username': username,
        'plan': pick(detail, 'package.name', 'package_name', 'plan', 'plan_name', 'package', default='—'),
        'status': str(status).replace('_', ' ').title() if status else '',
        'expiry': expiry,
        'expired': bool(expiry and expiry.timestamp() < datetime.now(expiry.tzinfo).timestamp()) if isinstance(expiry, datetime) else False,
        'used': used, 'limit': limit,
        'used_pct': min(100, round(used / limit * 100)) if used and limit else None,
        'remaining': max(0.0, limit - used) if used is not None and limit else None,
        'points': pick(detail, 'loyalty_points', 'points', 'loyalty_balance', 'loyalty.points'),
        'online': online, 'sessions': sessions[:20], 'payments': payments, 'errors': errors,
    }


def mask_device(value):
    """AA:BB:CC:DD:EE:FF -> AA:BB:••:••:EE:FF — enough to recognise, not to copy."""
    parts = re.split(r'[:-]', str(value))
    if len(parts) == 6:
        return ':'.join(parts[:2] + ['••', '••'] + parts[4:]).upper()
    text = str(value)
    return text[:4] + '…' + text[-3:] if len(text) > 9 else text


def usage_by_day(sessions, days=7):
    from datetime import date, timedelta
    today = date.today()
    buckets = {today - timedelta(days=i): 0.0 for i in range(days - 1, -1, -1)}
    for s in sessions:
        start = s['start']
        day = start.date() if isinstance(start, datetime) else start
        if day in buckets and s['total']:
            buckets[day] += s['total']
    peak = max(buckets.values()) or 1
    rows = [{'day': d, 'total': t, 'pct': round(t / peak * 100) if t else 0} for d, t in buckets.items()]
    return rows, sum(buckets.values())


# ---------------------------------------------------------------- Arkesel SMS
def sms_configured():
    return bool(getattr(settings, 'ARKESEL_API_KEY', ''))


def send_sms(phone, message):
    """Send one SMS through Arkesel's v2 API. Returns True on success; never raises."""
    if not sms_configured():
        log.warning('SMS not sent: ARKESEL_API_KEY is not set.')
        return False
    body = json.dumps({'sender': settings.ARKESEL_SENDER_ID[:11], 'message': message,
                       'recipients': [international(phone)]}).encode()
    req = urllib.request.Request('https://sms.arkesel.com/api/v2/sms/send', data=body, method='POST', headers={
        'api-key': settings.ARKESEL_API_KEY, 'Content-Type': 'application/json', 'Accept': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode('utf-8') or '{}')
        ok = str(data.get('status', '')).lower() == 'success'
        if not ok:
            log.warning('Arkesel rejected SMS: %s', data.get('message'))
        return ok
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        log.warning('Arkesel SMS failed: %s', exc)
        return False
