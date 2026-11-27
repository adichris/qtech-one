from unittest.mock import patch, MagicMock
from cryptography.fernet import Fernet
from django.contrib.auth.models import User
from django.test import TestCase,override_settings
from .tests import WorkspaceTests
from .models import IntegrationSettings,ExternalPlatform,AuditEvent,PriceSource
from .integration_settings import decrypt,encrypt,ConfiguredPasswordResetForm,public_socket
from .scraping import validated_destination


@override_settings(DEBUG=True,INTEGRATION_ENCRYPTION_KEY='',PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'],
    STORAGES={'staticfiles':{'BACKEND':'django.contrib.staticfiles.storage.StaticFilesStorage'}})
class ConnectionSettingsTests(TestCase):
    setUp=WorkspaceTests.setUp

    def data(self,**changes):
        data={'shopping_url':'https://shop.example.com/','legacy_url':'https://legacy.example.com/',
            'smtp_host':'smtp.example.com','smtp_port':'587','smtp_security':'starttls','smtp_username':'owner@example.com',
            'smtp_from_email':'owner@example.com','smtp_password':'private-smtp-secret',
            'price_source_hosts':'shop.example.com\nvendor.example.com',
            'wifi_provider':'Example WiFi','wifi_controller_url':'https://wifi.example.com/','wifi_site_id':'hall-2',
            'wifi_api_key':'private-controller-secret','hosting_provider':'Example Host','public_url':'https://one.example.com/',
            'hosting_notes':'Production destination','confirm_password':'test-only-password-812'}
        data.update(changes)
        return data

    def test_owner_saves_and_secrets_are_encrypted_and_hidden(self):
        response=self.client.post('/settings/connections/',self.data())
        self.assertEqual(response.status_code,302)
        config=IntegrationSettings.objects.get()
        self.assertNotEqual(config.smtp_password_ciphertext,'private-smtp-secret')
        self.assertEqual(decrypt(config.smtp_password_ciphertext),'private-smtp-secret')
        self.assertEqual(decrypt(config.wifi_api_key_ciphertext),'private-controller-secret')
        self.assertEqual(ExternalPlatform.objects.get(kind='shopping').url,'https://shop.example.com/')
        response=self.client.get('/settings/connections/')
        for secret in ['private-smtp-secret','private-controller-secret',config.smtp_password_ciphertext,config.wifi_api_key_ciphertext]:
            self.assertNotContains(response,secret)
        self.assertEqual(response['Cache-Control'],'private, no-store')
        self.assertNotIn('private-smtp-secret',AuditEvent.objects.get().action)

    def test_blank_secret_preserves_then_explicit_clear_removes(self):
        self.client.post('/settings/connections/',self.data())
        config=IntegrationSettings.objects.get()
        original=config.smtp_password_ciphertext
        self.client.post('/settings/connections/',self.data(smtp_password='',wifi_api_key=''))
        config.refresh_from_db()
        self.assertEqual(config.smtp_password_ciphertext,original)
        self.client.post('/settings/connections/',self.data(smtp_password='',wifi_api_key='',clear_smtp_password='on',clear_wifi_api_key='on'))
        config.refresh_from_db()
        self.assertEqual(config.smtp_password_ciphertext,'')
        self.assertEqual(config.wifi_api_key_ciphertext,'')

    def test_non_owners_cannot_read_or_write_secrets(self):
        for role in ['member','staff','manager']:
            self.client.force_login(self.member)
            self.member.membership_set.update(role=role)
            self.assertEqual(self.client.get('/settings/connections/').status_code,403)
            self.assertEqual(self.client.post('/settings/connections/',self.data()).status_code,403)
        self.assertFalse(IntegrationSettings.objects.exists())

    def test_password_confirmation_required(self):
        response=self.client.post('/settings/connections/',self.data(confirm_password='wrong'))
        self.assertContains(response,'Your password was not accepted.')
        self.assertFalse(IntegrationSettings.objects.exists())
        self.assertNotContains(response,'private-smtp-secret')

    def test_other_organisation_cannot_access_or_replace_settings(self):
        self.client.post('/settings/connections/',self.data())
        self.client.force_login(self.outsider)
        self.assertNotContains(self.client.get('/settings/connections/'),'hall-2')
        self.client.post('/settings/connections/',self.data(wifi_site_id='other-site',organisation=self.org.pk))
        self.assertEqual(IntegrationSettings.objects.for_org(self.org).get().wifi_site_id,'hall-2')
        self.assertEqual(IntegrationSettings.objects.for_org(self.other).get().wifi_site_id,'other-site')

    def test_dashboard_host_allowlist_is_org_scoped(self):
        self.client.post('/settings/connections/',self.data())
        validated_destination('https://shop.example.com/item',resolve=False,organisation=self.org)
        with self.assertRaises(ValueError):
            validated_destination('https://shop.example.com/item',resolve=False,organisation=self.other)
        from .forms import SourceForm
        form=SourceForm({'name':'Vendor','url':'https://shop.example.com/item','enabled':'on'},instance=PriceSource(organisation=self.org))
        self.assertTrue(form.is_valid(),form.errors)

    @override_settings(DEBUG=False,INTEGRATION_ENCRYPTION_KEY='')
    def test_production_rejects_credentials_without_key(self):
        # The form is tested directly; production HTTPS middleware is unrelated.
        from .integration_settings import ConnectionForm
        form=ConnectionForm(self.data(),user=self.owner,instance=IntegrationSettings(organisation=self.org))
        self.assertFalse(form.is_valid())
        self.assertIn('smtp_password',form.errors)

    @override_settings(DEBUG=False,INTEGRATION_ENCRYPTION_KEY=Fernet.generate_key().decode())
    def test_production_encryption_roundtrip(self):
        encrypted=encrypt('sensitive-value')
        self.assertEqual(decrypt(encrypted),'sensitive-value')

    def test_url_and_hostname_validation(self):
        for changes in [{'wifi_controller_url':'http://wifi.example.com/'},{'shopping_url':'https://user:password@shop.example.com/'},
            {'smtp_host':'127.0.0.1'},{'price_source_hosts':'http://shop.example.com/path'},{'smtp_port':'5432'}]:
            response=self.client.post('/settings/connections/',self.data(**changes))
            self.assertEqual(response.status_code,200)
            self.assertFalse(IntegrationSettings.objects.exists())

    def test_smtp_rejects_private_addresses(self):
        with patch('dqtech_apps.integrations.settings_views.socket.getaddrinfo',return_value=[(2,1,6,'',('127.0.0.1',587))]):
            with self.assertRaises(ValueError):
                public_socket('smtp.example.com',587,15)

    def test_recovery_uses_org_smtp_configuration(self):
        self.owner.email='owner@example.com'
        self.owner.save()
        self.client.post('/settings/connections/',self.data(smtp_enabled='on'))
        connection=MagicMock()
        with patch('dqtech_apps.integrations.settings_views.org_email_connection',return_value=connection):
            form=ConfiguredPasswordResetForm({'email':self.owner.email})
            self.assertTrue(form.is_valid())
            form.save(domain_override='one.example.com')
        message=connection.send_messages.call_args[0][0][0]
        self.assertEqual(message.from_email,'owner@example.com')
        self.assertEqual(message.to,['owner@example.com'])
        self.assertIn('/accounts/reset/',message.body)

    def test_settings_navigation_is_owner_only(self):
        self.assertContains(self.client.get('/workspace/'),'Settings &amp; connections')
        self.client.force_login(self.member)
        self.assertNotContains(self.client.get('/workspace/'),'Settings &amp; connections')

    def test_smtp_failure_does_not_reveal_account_existence(self):
        self.owner.email='owner@example.com'
        self.owner.save()
        self.client.post('/settings/connections/',self.data(smtp_enabled='on'))
        self.client.logout()
        with patch('dqtech_apps.integrations.settings_views.org_email_connection',side_effect=RuntimeError('Connection failed')):
            response=self.client.post('/accounts/password-reset/',{'email':self.owner.email})
        self.assertRedirects(response,'/accounts/password-reset/done/')
