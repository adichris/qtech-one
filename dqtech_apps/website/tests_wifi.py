from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from dqtech_apps.notifications.models import Notification
from dqtech_apps.organisations.models import Membership, Organisation
from .models import WifiContact, WifiPlan, WorkRequest
from .tests import FAST, VALID

WIFI = {'topic': 'subscribe', 'plan': '', 'name': 'Kofi Student', 'phone': '024 000 0000', 'email': '',
        'location': 'UENR Hall 2, room 214', 'message': '', 'consent': 'on', 'fax_number': ''}


@override_settings(**FAST)
class WifiTests(TestCase):
    def setUp(self):
        self.org = Organisation.objects.create(name='DQTECH', slug='dqtech')
        self.owner = User.objects.create_user('owner', email='owner@example.com', password='test-only-password-812')
        Membership.objects.create(user=self.owner, organisation=self.org, role='owner')

    def test_seeded_plans_and_contacts_render(self):
        self.assertEqual(list(WifiPlan.objects.values_list('name', 'validity_days', 'price')),
                         [('1 GB', 1, 3), ('3 GB', 3, 7), ('5 GB', 4, 10), ('10 GB', 6, 16), ('20 GB', 7, 25)])
        self.assertEqual(WifiContact.objects.get(name='Chris').international(), '233599784780')
        page = self.client.get('/wifi/')
        self.assertContains(page, 'Starlink-Powered WiFi')
        self.assertContains(page, 'GH₵25<')
        self.assertContains(page, 'https://wa.me/233247024401')
        self.assertContains(page, 'MoMo prompt')
        self.assertContains(self.client.get('/'), 'Starlink-powered WiFi')

    def test_subscribe_with_plan_needs_no_email(self):
        plan = WifiPlan.objects.get(name='10 GB')
        self.assertContains(self.client.get(f'/wifi/?plan={plan.pk}'), f'value="{plan.pk}" selected')
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post('/wifi/', {**WIFI, 'plan': plan.pk})
        self.assertRedirects(response, '/request-work/received/')
        obj = WorkRequest.objects.get()
        self.assertEqual((obj.kind, obj.email, obj.phone), ('wifi', '', '024 000 0000'))
        self.assertIn('10 GB', obj.title)
        self.assertIn('UENR Hall 2', obj.details)
        self.assertContains(self.client.get('/request-work/received/'), 'call or WhatsApp you')
        self.assertTrue(Notification.objects.filter(user=self.owner, title__startswith='New WiFi enquiry').exists())
        self.assertEqual([m.to for m in mail.outbox], [['owner@example.com']])  # no confirmation without an email

    def test_support_needs_message_and_valid_phone(self):
        self.client.post('/wifi/', {**WIFI, 'topic': 'support'})
        self.client.post('/wifi/', {**WIFI, 'phone': '12'})
        self.client.post('/wifi/', {**WIFI, 'fax_number': 'bot'})
        self.assertFalse(WorkRequest.objects.exists())

    def test_general_request_still_requires_email_and_accepts_any_job(self):
        self.client.post('/request-work/', {**VALID, 'kind': 'job', 'email': ''})
        self.assertFalse(WorkRequest.objects.exists())
        self.client.post('/request-work/', {**VALID, 'kind': 'job'})
        self.assertEqual(WorkRequest.objects.get().kind, 'job')
        self.assertContains(self.client.get('/request-work/'), 'Request a job or any digital solution')

    def test_inbox_filters_by_type(self):
        self.client.post('/wifi/', WIFI)
        self.client.post('/request-work/', VALID)
        self.client.force_login(self.owner)
        page = self.client.get('/enquiries/?kind=wifi')
        self.assertContains(page, 'WiFi: Subscribe')
        self.assertNotContains(page, 'School website')
