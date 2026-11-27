from django.contrib.auth.models import User
from django.test import TestCase, override_settings
from dqtech_apps.audit.models import AuditEvent
from dqtech_apps.organisations.models import Membership, Organisation

FAST = dict(STORAGES={'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}},
            PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
PW = 'test-only-password-812'


@override_settings(**FAST)
class WorkspaceSetupTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_superuser('admin', 'admin@example.com', PW)

    def test_superuser_without_membership_is_sent_to_setup_not_403(self):
        self.client.force_login(self.admin)
        self.assertRedirects(self.client.get('/workspace/'), '/setup/workspace/', fetch_redirect_response=False)
        self.assertRedirects(self.client.get('/requests/'), '/setup/workspace/', fetch_redirect_response=False)
        self.assertContains(self.client.get('/setup/workspace/'), 'Set up your workspace')

    def test_create_organisation_requires_password_then_makes_owner(self):
        self.client.force_login(self.admin)
        data = {'action': 'create', 'name': 'Digital Quotient Technologies', 'slug': 'dqtech', 'password': 'wrong'}
        self.assertContains(self.client.post('/setup/workspace/', data), 'That password is not correct')
        self.assertFalse(Organisation.objects.exists())
        response = self.client.post('/setup/workspace/', {**data, 'password': PW})
        self.assertRedirects(response, '/workspace/', fetch_redirect_response=False)
        org = Organisation.objects.get(slug='dqtech')
        self.assertEqual(Membership.objects.get(user=self.admin).role, 'owner')
        self.assertTrue(AuditEvent.objects.filter(organisation=org, actor=self.admin).exists())
        self.assertEqual(self.client.get('/workspace/').status_code, 200)
        self.assertRedirects(self.client.get('/setup/workspace/'), '/workspace/', fetch_redirect_response=False)

    def test_join_existing_organisation_and_restore_suspended_membership(self):
        org = Organisation.objects.create(name='DQTECH', slug='dqtech')
        Membership.objects.create(user=self.admin, organisation=org, role='member', active=False)
        self.client.force_login(self.admin)
        self.client.post('/setup/workspace/', {'action': 'join', 'organisation': org.pk, 'password': PW})
        m = Membership.objects.get(user=self.admin, organisation=org)
        self.assertEqual((m.role, m.active), ('owner', True))

    def test_duplicate_slug_rejected(self):
        Organisation.objects.create(name='DQTECH', slug='dqtech')
        self.client.force_login(self.admin)
        self.client.post('/setup/workspace/', {'action': 'create', 'name': 'Other', 'slug': 'dqtech', 'password': PW})
        self.assertEqual(Organisation.objects.count(), 1)
        self.assertFalse(Membership.objects.exists())

    def test_regular_user_without_membership_gets_clear_page_and_no_setup(self):
        user = User.objects.create_user('nobody', password=PW)
        self.client.force_login(user)
        response = self.client.get('/workspace/')
        self.assertEqual(response.status_code, 403)
        self.assertContains(response, 'not in a workspace yet', status_code=403)
        self.assertEqual(self.client.get('/setup/workspace/').status_code, 403)
        self.client.post('/setup/workspace/', {'action': 'create', 'name': 'X', 'slug': 'x', 'password': PW})
        self.assertFalse(Organisation.objects.exists())
