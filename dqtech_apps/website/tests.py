from datetime import timedelta
from django.contrib.auth.models import User
from django.core import mail
from django.test import TestCase, override_settings
from django.utils import timezone
from dqtech_apps.academy.models import Course
from dqtech_apps.classrooms.models import ClassroomSession
from dqtech_apps.directory.models import PriceListing
from dqtech_apps.notifications.models import EmailPreference, Notification
from dqtech_apps.organisations.models import Membership, Organisation
from dqtech_apps.services.models import ServiceRequest
from dqtech_apps.study.models import StudyGroup
from .models import Programme, StaffProfile, WorkRequest

FAST = dict(STORAGES={'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}},
            PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'],
            EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend', DQTECH_EMAIL_ALERTS=True)

VALID = {'kind': 'website', 'title': 'School website', 'details': 'We need a five page website for our school with a contact form.',
         'budget': 'medium', 'timeline': 'month', 'name': 'Ama Client', 'email': 'ama@example.com', 'phone': '', 'company': 'Hilltop School',
         'consent': 'on', 'fax_number': ''}


@override_settings(**FAST)
class PublicSiteTests(TestCase):
    def setUp(self):
        self.org = Organisation.objects.create(name='DQTECH', slug='dqtech')
        self.other = Organisation.objects.create(name='Other', slug='other')
        self.owner = User.objects.create_user('owner', email='owner@example.com', password='test-only-password-812')
        self.member = User.objects.create_user('member', email='member@example.com', password='test-only-password-812')
        Membership.objects.create(user=self.owner, organisation=self.org, role='owner')
        Membership.objects.create(user=self.member, organisation=self.org, role='member')

    def test_seeded_programmes_and_staff_profile(self):
        self.assertTrue(Programme.objects.filter(slug='website-design-development').exists())
        person = StaffProfile.objects.get(slug='addai-christopher')
        response = self.client.get(person.get_absolute_url())
        self.assertContains(response, 'Addai Christopher')
        self.assertContains(response, 'Work with Addai')

    def test_public_pages_render_anonymously(self):
        for url in ['/', '/about/', '/programmes/', '/programmes/website-design-development/', '/people/',
                    '/request-work/', '/request-work/?type=drone', '/courses/', '/events/', '/community/', '/prices/']:
            self.assertEqual(self.client.get(url).status_code, 200, url)

    def test_signed_in_users_see_public_site_at_root_and_workspace_separately(self):
        self.client.force_login(self.owner)
        home = self.client.get('/')
        self.assertContains(home, 'Request work')
        self.assertContains(home, 'href="/workspace/"')
        self.assertContains(self.client.get('/workspace/'), 'Website enquiries')
        self.assertRedirects(self.client.get('/home/'), '/', status_code=301)

    def test_unpublished_hidden(self):
        Programme.objects.filter(slug='telegenic-training').update(published=False)
        StaffProfile.objects.update(published=False)
        self.assertEqual(self.client.get('/programmes/telegenic-training/').status_code, 404)
        self.assertEqual(self.client.get('/people/addai-christopher/').status_code, 404)

    def test_request_creates_enquiry_notifies_and_emails(self):
        with self.captureOnCommitCallbacks(execute=True):
            response = self.client.post('/request-work/?staff=addai-christopher&programme=website-design-development', VALID)
        self.assertRedirects(response, '/request-work/received/')
        obj = WorkRequest.objects.get()
        self.assertEqual(obj.organisation, self.org)
        self.assertEqual(obj.programme.slug, 'website-design-development')
        self.assertEqual(obj.preferred_staff.slug, 'addai-christopher')
        self.assertContains(self.client.get('/request-work/received/'), obj.reference)
        self.assertTrue(Notification.objects.filter(user=self.owner).exists())
        self.assertFalse(Notification.objects.filter(user=self.member).exists())
        recipients = sorted(addr for m in mail.outbox for addr in m.to)
        self.assertEqual(recipients, ['ama@example.com', 'owner@example.com'])

    def test_honeypot_and_consent_reject(self):
        self.client.post('/request-work/', {**VALID, 'fax_number': 'spam'})
        data = dict(VALID); data.pop('consent')
        self.client.post('/request-work/', data)
        self.assertFalse(WorkRequest.objects.exists())

    def test_public_listings_are_opt_in_and_org_scoped(self):
        start = timezone.now() + timedelta(days=2)
        Course.objects.create(organisation=self.org, title='Public Python', category='Digital', summary='s', instructor='T', duration='1w', start_date=timezone.localdate(), public=True)
        Course.objects.create(organisation=self.org, title='Private Python', category='Digital', summary='s', instructor='T', duration='1w', start_date=timezone.localdate())
        Course.objects.create(organisation=self.other, title='Other Python', category='Digital', summary='s', instructor='T', duration='1w', start_date=timezone.localdate(), public=True)
        ClassroomSession.objects.create(organisation=self.org, title='Open Lab', host='T', starts_at=start, ends_at=start + timedelta(hours=1), public=True)
        StudyGroup.objects.create(organisation=self.org, title='Hidden Circle', topic='x', description='d', meeting_note='m')
        PriceListing.objects.create(organisation=self.org, product='Arduino Uno', category='Boards', vendor='V', price='100', observed_at=timezone.now(), public=True)
        courses = self.client.get('/courses/')
        self.assertContains(courses, 'Public Python')
        self.assertNotContains(courses, 'Private Python')
        self.assertNotContains(courses, 'Other Python')
        self.assertContains(self.client.get('/events/'), 'Open Lab')
        self.assertNotContains(self.client.get('/community/'), 'Hidden Circle')
        self.assertContains(self.client.get('/prices/?q=arduino'), 'Arduino Uno')
        private = Course.objects.get(title='Private Python')
        self.assertEqual(self.client.get(f'/courses/{private.pk}/').status_code, 404)


@override_settings(**FAST)
class EnquiryInboxTests(TestCase):
    def setUp(self):
        self.org = Organisation.objects.create(name='DQTECH', slug='dqtech')
        self.owner = User.objects.create_user('owner', email='owner@example.com', password='test-only-password-812')
        self.member = User.objects.create_user('member', password='test-only-password-812')
        Membership.objects.create(user=self.owner, organisation=self.org, role='owner')
        Membership.objects.create(user=self.member, organisation=self.org, role='member')
        self.enquiry = WorkRequest.objects.create(organisation=self.org, kind='website', name='Ama', email='ama@example.com',
                                                  title='School website', details='Five pages and a contact form please.')

    def test_members_cannot_view_inbox(self):
        self.client.force_login(self.member)
        self.assertEqual(self.client.get('/enquiries/').status_code, 403)
        self.assertEqual(self.client.get(f'/enquiries/{self.enquiry.pk}/').status_code, 403)

    def test_owner_updates_and_converts(self):
        self.client.force_login(self.owner)
        self.assertContains(self.client.get('/enquiries/'), 'School website')
        self.client.post(f'/enquiries/{self.enquiry.pk}/', {'status': 'contacted', 'internal_notes': 'Called'})
        self.enquiry.refresh_from_db()
        self.assertEqual(self.enquiry.status, 'contacted')
        response = self.client.post(f'/enquiries/{self.enquiry.pk}/convert/')
        self.enquiry.refresh_from_db()
        sr = ServiceRequest.objects.get()
        self.assertRedirects(response, f'/requests/{sr.pk}/', fetch_redirect_response=False)
        self.assertEqual((sr.service, self.enquiry.status, self.enquiry.service_request), ('web', 'converted', sr))
        self.assertIn('ama@example.com', sr.description)
        self.client.post(f'/enquiries/{self.enquiry.pk}/convert/')
        self.assertEqual(ServiceRequest.objects.count(), 1)


@override_settings(**FAST)
class EmailAlertTests(TestCase):
    def setUp(self):
        self.org = Organisation.objects.create(name='DQTECH', slug='dqtech')
        self.user = User.objects.create_user('u', email='u@example.com', password='test-only-password-812')
        Membership.objects.create(user=self.user, organisation=self.org, role='member')

    def test_notification_sends_email_unless_disabled(self):
        with self.captureOnCommitCallbacks(execute=True):
            Notification.objects.create(organisation=self.org, user=self.user, title='Quote ready', url='/requests/')
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('Quote ready', mail.outbox[0].subject)
        self.assertIn('/requests/', mail.outbox[0].body)
        EmailPreference.objects.create(user=self.user, email_alerts=False)
        with self.captureOnCommitCallbacks(execute=True):
            Notification.objects.create(organisation=self.org, user=self.user, title='Second', url='/')
        self.assertEqual(len(mail.outbox), 1)

    def test_toggle_on_notifications_page(self):
        self.client.force_login(self.user)
        self.assertContains(self.client.get('/notifications/'), 'Email alerts')
        self.client.post('/notifications/', {'action': 'email'})
        self.assertFalse(EmailPreference.objects.get(user=self.user).email_alerts)
        self.client.post('/notifications/', {'action': 'email', 'email_alerts': 'on'})
        self.assertTrue(EmailPreference.objects.get(user=self.user).email_alerts)
