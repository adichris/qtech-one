import re
from datetime import date, datetime, timedelta
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings

from . import centipid
from .tests import FAST

CONFIGURED = {**FAST, 'CENTIPID_BASE_URL': 'https://isp.example', 'CENTIPID_API_KEY': 'test-key',
              'ARKESEL_API_KEY': 'test-sms-key', 'ARKESEL_SENDER_ID': 'DQ WiFi'}
today = datetime.now().replace(microsecond=0)

SHARED = ['errors', 'name', 'auth', 'onboarding', 'branding', 'sidebarCounts']
LAYOUT = {'errors': {}, 'name': 'DQ', 'auth': {'user': {'id': 1, 'name': 'Staff', 'email': 'staff@isp.example'}},
          'onboarding': {'steps': [{'key': 'router', 'label': 'Add a router', 'href': '/nas', 'done': True}]},
          'branding': {'support_number': '0200000000'}, 'sidebarCounts': {'users': 2}}


def inertia(component, sharedProps=SHARED, **page):
    return {'component': component, 'url': '/', 'version': 'x', 'sharedProps': sharedProps, 'props': {**LAYOUT, **page}}


SESSION = dict(duration_sec=600, framed_ip='10.5.50.12', mac='AA:BB:CC:DD:EE:FF', nas_ip='10.0.0.1', nas_id=1,
               nas_name='Hall 2', can_disconnect=True, terminate='')

# Field names copied from a real Centipid probe (values invented).
FAKE = {
    '/users': {**inertia('users/List', contacts={'current_page': 1, 'data': [
        {'id': 7, 'name': 'kofi', 'full_name': 'Kofi Mensah', 'phone': '0241234567', 'expires_at': (today + timedelta(days=2)).isoformat(),
         'expired': False, 'online': False, 'mac_address': 'AA:BB:CC:DD:EE:FF',
         'package': {'id': 3, 'name': '5 GB', 'speed': '10M/10M', 'fup_enabled': True, 'fup_limit_gb': 5}},
        {'id': 8, 'name': 'ama', 'full_name': 'Ama', 'phone': '0551234567', 'expired': True, 'online': False}]},
        contacts_total=2, packages=[{'id': 3, 'name': '5 GB'}]),
        'scrollProps': {'contacts': {'pageName': 'page', 'currentPage': 1}}},
    '/users/7': inertia('users/Show',
        user={'id': 7, 'name': 'kofi', 'first_name': 'Kofi', 'last_name': 'Mensah', 'display_name': 'Kofi Mensah',
              'phone': '0241234567', 'password': 'hall2-wifi-77', 'status': 1, 'is_paused': False, 'expiry_pending': False,
              'expires_at': (today + timedelta(days=2)).isoformat(), 'loyalty_points': 40},
        plan={'id': 3, 'name': '5 GB', 'speed': '10M/10M', 'duration': '4 days', 'fup_enabled': True, 'fup_limit_gb': 5},
        fup_used_bytes=None, online=None,
        vitals={'total_paid': 10, 'total_paid_label': 'GH₵10', 'session_count': 2, 'month_bytes': 2126008812},
        sessions=[],
        payments=[{'id': 91, 'receipt': 'MP123', 'amount': 10, 'method': 'mobile_money', 'type': 'package',
                   'created_at': today.isoformat(), 'in_progress': False}],
        package_history=[{'id': 1, 'package': '5 GB', 'receipt': 'MP123', 'amount': 10}]),
    '/users/7/sessions': {'from': '', 'to': '', 'props': {'data': [
        {'id': 2, 'started_at': today.isoformat(), 'stopped_at': None, 'is_open': True,
         'bytes_in': 100 * 1024 ** 2, 'bytes_out': 900 * 1024 ** 2, **SESSION},
        {'id': 1, 'started_at': (today - timedelta(days=1)).isoformat(), 'stopped_at': today.isoformat(), 'is_open': False,
         'bytes_in': 0, 'bytes_out': 1024 ** 3, **SESSION}], 'meta': {'total': 2}}},
    '/active-users': inertia('users/Active', rows=[{'user_id': 7, 'username': 'kofi', 'package_speed': '10M/10M'},
                                                   {'user_id': 99, 'username': 'someone'}],
                             totals={'online': 2}),
}


def fake_get(path, params=None, cache_seconds=60, keep_secrets=False):
    data = FAKE.get(path, {'props': {}})
    return data if keep_secrets else centipid.scrub(data)


@override_settings(**CONFIGURED)
@mock.patch.object(centipid, 'centipid_get', side_effect=fake_get)
class WifiAccountTests(TestCase):
    def setUp(self):
        cache.clear()

    def sign_in(self, send_sms):
        self.client.post('/wifi/account/', {'action': 'send', 'phone': '+233 24 123 4567'})
        code = re.search(r'\b(\d{6})\b', send_sms.call_args[0][1]).group(1)
        return self.client.post('/wifi/account/', {'action': 'verify', 'code': code})

    def test_not_configured_shows_contact_option(self, _get):
        with self.settings(CENTIPID_API_KEY=''):
            page = self.client.get('/wifi/account/')
        self.assertContains(page, 'Self-service is being set up')

    @mock.patch.object(centipid, 'send_sms', return_value=True)
    def test_code_goes_to_the_number_on_the_account_and_unlocks_dashboard(self, send_sms, _get):
        self.assertContains(self.client.get('/wifi/account/'), 'Text me a code')
        self.sign_in(send_sms)
        self.assertEqual(send_sms.call_args[0][0], '0241234567')
        page = self.client.get('/wifi/account/')
        self.assertContains(page, 'Hello, Kofi Mensah.')
        self.assertContains(page, '5 GB')
        self.assertContains(page, 'Online now')
        self.assertContains(page, '40')                     # loyalty points
        self.assertContains(page, '1.98 GB')                # data used across sessions
        self.assertContains(page, 'AA:BB:••:••:EE:FF')      # masked device
        self.assertContains(page, '/wifi/account/receipts/91.pdf')
        self.assertContains(page, 'Mobile Money')
        self.assertContains(page, '10M/10M')
        self.assertNotContains(page, 'someone')             # another subscriber
        self.assertNotContains(page, 'test-key')
        self.assertEqual(page['Cache-Control'].count('no-cache') + page['Cache-Control'].count('no-store') > 0, True)

    @mock.patch.object(centipid, 'send_sms', return_value=True)
    def test_unknown_number_gets_same_response_and_no_sms(self, send_sms, _get):
        resp = self.client.post('/wifi/account/', {'action': 'send', 'phone': '0209999999'}, follow=True)
        self.assertContains(resp, 'Enter your code')
        send_sms.assert_not_called()

    @mock.patch.object(centipid, 'send_sms', return_value=True)
    def test_wrong_codes_lock_out_after_five(self, send_sms, _get):
        self.client.post('/wifi/account/', {'action': 'send', 'phone': '0241234567'})
        real = re.search(r'\b(\d{6})\b', send_sms.call_args[0][1]).group(1)
        wrong = '000000' if real != '000000' else '111111'
        for _ in range(4):
            self.assertContains(self.client.post('/wifi/account/', {'action': 'verify', 'code': wrong}), 'wrong or has expired')
        self.client.post('/wifi/account/', {'action': 'verify', 'code': wrong})
        self.client.post('/wifi/account/', {'action': 'verify', 'code': real})
        self.assertNotContains(self.client.get('/wifi/account/'), 'Hello, Kofi')

    @mock.patch.object(centipid, 'send_sms', return_value=True)
    def test_sms_sends_are_rate_limited_per_number(self, send_sms, _get):
        for _ in range(3):
            self.client.post('/wifi/account/', {'action': 'send', 'phone': '0241234567'})
        resp = self.client.post('/wifi/account/', {'action': 'send', 'phone': '0241234567'}, follow=True)
        self.assertContains(resp, 'Too many codes')
        self.assertEqual(send_sms.call_count, 3)

    @mock.patch.object(centipid, 'send_sms', return_value=True)
    @mock.patch.object(centipid, 'centipid_file', return_value=(b'%PDF-1.4 test', 'application/pdf'))
    def test_receipts_only_for_own_payments(self, file, send_sms, _get):
        self.assertRedirects(self.client.get('/wifi/account/statement.pdf'), '/wifi/account/', fetch_redirect_response=False)
        self.sign_in(send_sms)
        self.client.get('/wifi/account/')
        own = self.client.get('/wifi/account/receipts/91.pdf')
        self.assertEqual(own['Content-Type'], 'application/pdf')
        file.assert_called_with('/payments/91/receipt/pdf')
        self.assertEqual(self.client.get('/wifi/account/receipts/92.pdf').status_code, 404)
        self.client.get('/wifi/account/statement.pdf')
        file.assert_called_with('/users/7/statement.pdf')

    @mock.patch.object(centipid, 'send_sms', return_value=True)
    def test_sign_out(self, send_sms, _get):
        self.sign_in(send_sms)
        self.client.post('/wifi/account/', {'action': 'signout'})
        self.assertContains(self.client.get('/wifi/account/'), 'Text me a code')


    def test_password_sign_in_with_captive_portal_details(self, _get):
        page = self.client.get('/wifi/account/')
        self.assertContains(page, 'Sign in with your WiFi login')
        self.assertContains(page, 'Lost your WiFi login?')
        resp = self.client.post('/wifi/account/', {'action': 'password', 'username': 'KOFI ', 'password': 'hall2-wifi-77'}, follow=True)
        self.assertContains(resp, 'Hello, Kofi Mensah.')
        self.assertNotContains(resp, 'hall2-wifi-77')

    def test_wrong_password_and_lockout(self, _get):
        for _ in range(5):
            resp = self.client.post('/wifi/account/', {'action': 'password', 'username': 'kofi', 'password': 'nope'})
            self.assertContains(resp, 'don’t match')
        resp = self.client.post('/wifi/account/', {'action': 'password', 'username': 'kofi', 'password': 'hall2-wifi-77'}, follow=True)
        self.assertContains(resp, 'Too many attempts')
        self.assertNotContains(resp, 'Hello, Kofi')

    def test_unknown_username_fails_the_same_way(self, _get):
        resp = self.client.post('/wifi/account/', {'action': 'password', 'username': 'nobody', 'password': 'x'})
        self.assertContains(resp, 'don’t match')

    def test_password_not_exposed_by_centipid(self, _get):
        FAKE['/users/7']['props']['user'].pop('password')
        try:
            resp = self.client.post('/wifi/account/', {'action': 'password', 'username': 'kofi', 'password': 'hall2-wifi-77'}, follow=True)
            self.assertContains(resp, 'Use an SMS code instead')
        finally:
            FAKE['/users/7']['props']['user']['password'] = 'hall2-wifi-77'

    def test_network_portal_line(self, _get):
        page = self.client.get('/wifi/account/')
        self.assertContains(page, 'On the Digital Quotient WiFi right now?')
        self.assertContains(page, 'href="https://isp.example"')
        with self.settings(DQTECH_WIFI_PORTAL_URL='portal.example/login'):
            self.assertContains(self.client.get('/wifi/'), 'href="https://portal.example/login"')

    def test_password_login_can_be_switched_off(self, _get):
        with self.settings(WIFI_PASSWORD_LOGIN=False):
            page = self.client.get('/wifi/account/')
        self.assertNotContains(page, 'Sign in with your WiFi login')
        self.assertContains(page, 'Text me a code')


class HelperTests(TestCase):
    def test_shared_props_are_ignored(self):
        rows = centipid.records(FAKE['/users'])
        self.assertEqual([r['id'] for r in rows], [7, 8])
        detail = {'sharedProps': ['auth'], 'props': {'auth': {'user': {'id': 1}}, 'contact': {'id': 7, 'name': 'K'}}}
        self.assertEqual(centipid.record(detail), {'id': 7, 'name': 'K'})

    def test_base_url_adds_https(self):
        with self.settings(CENTIPID_BASE_URL='digitalquotient.centipidbilling.com/'):
            self.assertEqual(centipid.base_url(), 'https://digitalquotient.centipidbilling.com')
        with self.settings(CENTIPID_BASE_URL='https://isp.example'):
            self.assertEqual(centipid.base_url(), 'https://isp.example')

    def test_scrub_removes_passwords_everywhere(self):
        data = {'props': {'users': {'data': [{'id': 1, 'Password': 'a', 'radius_password': 'b', 'name': 'x'}]}}}
        self.assertEqual(centipid.scrub(data), {'props': {'users': {'data': [{'id': 1, 'name': 'x'}]}}})

    def test_parsing_helpers(self):
        self.assertEqual(centipid.phone_tail('+233 24-123-4567'), '241234567')
        self.assertEqual(centipid.international('024 123 4567'), '233241234567')
        self.assertEqual(centipid.to_bytes('2 GB'), 2 * 1024 ** 3)
        self.assertEqual(centipid.human_bytes(1536 * 1024 ** 2), '1.50 GB')
        self.assertEqual(centipid.pick({'package': {'name': 'X'}}, 'package.name'), 'X')
        rows, total = centipid.usage_by_day([{'start': datetime.combine(date.today(), datetime.min.time()), 'total': 10.0}])
        self.assertEqual((len(rows), total, rows[-1]['pct']), (7, 10.0, 100))
