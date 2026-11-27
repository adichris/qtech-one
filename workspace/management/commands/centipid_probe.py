"""Show the shape (keys and value types, not the values) of Centipid responses for one subscriber.

    python manage.py centipid_probe 0241234567
    python manage.py centipid_probe 0241234567 --sms   # also sends a test SMS through Arkesel
"""
from django.core.management.base import BaseCommand, CommandError

from dqtech_apps.website import centipid


def shape(value, depth=0, max_depth=4):
    pad = '  ' * depth
    if isinstance(value, dict):
        lines = []
        for k, v in list(value.items())[:40]:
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

    def handle(self, phone, sms=False, **opts):
        if not centipid.centipid_configured():
            raise CommandError('Set CENTIPID_BASE_URL and CENTIPID_API_KEY first.')
        try:
            users = centipid.centipid_get('/users', {'search': phone}, cache_seconds=0)
            self.stdout.write(self.style.MIGRATE_HEADING('GET /users?search=…'))
            self.stdout.write(shape(users))
            sub = centipid.find_subscriber(phone)
            if not sub:
                self.stdout.write(self.style.WARNING('No subscriber matched that phone number exactly.'))
                return
            sid = centipid.pick(sub, 'id', 'uuid')
            raw = centipid.record(centipid.centipid_get(f'/users/{sid}', keep_secrets=True), 'user', 'subscriber', 'customer')
            found = [k for k in centipid.SECRET_KEYS if raw.get(k) not in (None, '')]
            self.stdout.write(self.style.MIGRATE_HEADING('WiFi password sign-in'))
            self.stdout.write(f'  password field: {found[0] if found else "NOT RETURNED — username/password sign-in will not work; SMS codes still do"}')
            for path in (f'/users/{sid}', f'/users/{sid}/sessions', '/active-users'):
                self.stdout.write(self.style.MIGRATE_HEADING(f'GET {path}'))
                self.stdout.write(shape(centipid.centipid_get(path, cache_seconds=0)))
            summary = centipid.account_summary(sub)
            self.stdout.write(self.style.MIGRATE_HEADING('Fields the customer page found'))
            for key in ('plan', 'status', 'expiry', 'used', 'limit', 'points', 'online'):
                self.stdout.write(f'  {key}: {"found" if summary[key] not in (None, "", "—", False) else "MISSING"}')
            self.stdout.write(f"  sessions: {len(summary['sessions'])}  payments: {len(summary['payments'])}  errors: {summary['errors'] or 'none'}")
        except centipid.CentipidError as exc:
            raise CommandError(str(exc))
        if sms:
            ok = centipid.send_sms(phone, 'Test message from DQTECH ONE — Arkesel SMS is working.')
            self.stdout.write(self.style.SUCCESS('SMS sent.') if ok else self.style.ERROR('SMS failed — check ARKESEL_API_KEY and sender ID.'))
