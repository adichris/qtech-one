"""Show the shape (keys and value types, not the values) of Centipid responses for one subscriber.

    python manage.py centipid_probe 0241234567
    python manage.py centipid_probe 0241234567 --sms   # also sends a test SMS through Arkesel
"""
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from dqtech_apps.website import centipid


def page_shape(payload):
    """Only the page's own data — the shared sidebar/branding props are skipped."""
    own = centipid.page_props(payload)
    extra = {k: payload[k] for k in ('scrollProps', 'deferredProps') if isinstance(payload, dict) and payload.get(k)}
    return shape({'page props': own, **extra})


def shape(value, depth=0, max_depth=5):
    pad = '  ' * depth
    if isinstance(value, dict):
        lines = []
        for k, v in list(value.items())[:80]:
            if isinstance(v, (dict, list)) and depth < max_depth:
                lines.append(f'{pad}{k}:')
                lines.append(shape(v, depth + 1, max_depth))
            else:
                lines.append(f'{pad}{k}: {type(v).__name__}')
        return '\n'.join(lines)
    if isinstance(value, list):
        if not value:
            return f'{pad}[] (empty)'
        return f'{pad}[{len(value)} items] first item:\n' + shape(value[0], depth + 1, max_depth)
    return f'{pad}{type(value).__name__}'


class Command(BaseCommand):
    help = 'Inspect Centipid response fields for one subscriber (prints keys only).'

    def add_arguments(self, parser):
        parser.add_argument('phone')
        parser.add_argument('--sms', action='store_true', help='Send a test SMS to this number via Arkesel.')
        parser.add_argument('--paths', action='store_true', help='Only test which paths and header styles Centipid answers.')

    def handle(self, phone, sms=False, paths=False, **opts):
        if not centipid.centipid_configured():
            raise CommandError('Set CENTIPID_BASE_URL and CENTIPID_API_KEY first.')
        try:
            host = centipid.base_url()
        except centipid.CentipidError as exc:
            raise CommandError(str(exc))
        key = settings.CENTIPID_API_KEY
        self.stdout.write(f'Workspace: {host}')
        self.stdout.write(f'Key: {len(key)} characters, starts {key[:3]!r}…  (Centipid keys look like 12|…)')
        self.stdout.write(f'Header style in use: {getattr(settings, "CENTIPID_HEADER_STYLE", "curl")}')
        self.stdout.write(self.style.MIGRATE_HEADING('Path check (status / type / JSON?)'))
        working = {}
        for path in ('/packages', '/users', f'/users?search={phone}', '/active-users', '/payments'):
            row = []
            for style in centipid.HEADER_STYLES:
                status, ctype, is_json = centipid.diagnose(path, style)
                row.append(f'{style}: {status} {ctype.split(";")[0] or "-"}{" JSON" if is_json else ""}')
                if status == 200 and is_json:
                    working.setdefault(style, 0)
                    working[style] += 1
            self.stdout.write(f'  {path:<28} ' + ' | '.join(row))
        if working:
            best = max(working, key=working.get)
            self.stdout.write(self.style.SUCCESS(f'Best header style: {best}  →  set CENTIPID_HEADER_STYLE={best} in .env if it differs.'))
        else:
            self.stdout.write(self.style.ERROR('No path returned JSON. 401 = key wrong/revoked, 403 = permission not ticked, '
                                               '404 everywhere = wrong workspace address (use the one you sign in at), 402 = subscription expired.'))
        if paths:
            return
        try:
            users = centipid.centipid_get('/users', {'search': phone}, cache_seconds=0)
            self.stdout.write(self.style.MIGRATE_HEADING('GET /users?search=…'))
            self.stdout.write(page_shape(users))
            self.stdout.write(f'  -> rows found: {len(centipid.records(users))}')
            sub = centipid.find_subscriber(phone)
            if not sub:
                self.stdout.write(self.style.WARNING('No subscriber matched that phone number exactly.'))
                rows = centipid.records(users)
                if rows:
                    phoneish = sorted({k for r in rows for k, v in r.items() if len(centipid.digits(v)) >= 9 and not isinstance(v, bool)})
                    self.stdout.write(f'  Fields in the rows that hold 9+ digits: {", ".join(phoneish) or "none"}')
                return
            sid = centipid.pick(sub, 'id', 'uuid')
            raw = centipid.record(centipid.centipid_get(f'/users/{sid}', keep_secrets=True), 'user', 'subscriber', 'customer')
            found = [k for k in centipid.SECRET_KEYS if raw.get(k) not in (None, '')]
            self.stdout.write(self.style.MIGRATE_HEADING('WiFi password sign-in'))
            self.stdout.write(f'  password field: {found[0] if found else "NOT RETURNED — username/password sign-in will not work; SMS codes still do"}')
            for path in (f'/users/{sid}', f'/users/{sid}/sessions', '/active-users'):
                self.stdout.write(self.style.MIGRATE_HEADING(f'GET {path}'))
                data = centipid.centipid_get(path, cache_seconds=0)
                self.stdout.write(page_shape(data))
                self.stdout.write(f'  -> rows found: {len(centipid.records(data))}')
            summary = centipid.account_summary(sub)
            self.stdout.write(self.style.MIGRATE_HEADING('Fields the customer page found'))
            for key in ('plan', 'status', 'expiry', 'used', 'limit', 'points', 'online'):
                value = summary[key]
                if isinstance(value, bool) or isinstance(value, (int, float)):
                    shown = f'found ({type(value).__name__})'
                elif value in (None, '', '—'):
                    shown = 'none' if key == 'limit' else 'MISSING'
                else:
                    shown = 'found'
                self.stdout.write(f'  {key}: {shown}')
            self.stdout.write('  (limit "none" is normal for plans without a fair-use cap)')
            self.stdout.write(f"  sessions: {len(summary['sessions'])}  payments: {len(summary['payments'])}  errors: {summary['errors'] or 'none'}")
        except centipid.CentipidError as exc:
            raise CommandError(str(exc))
        if sms:
            ok = centipid.send_sms(phone, 'Test message from DQTECH ONE — Arkesel SMS is working.')
            self.stdout.write(self.style.SUCCESS('SMS sent.') if ok else self.style.ERROR('SMS failed — check ARKESEL_API_KEY and sender ID.'))
