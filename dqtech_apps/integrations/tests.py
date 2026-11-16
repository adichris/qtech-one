import hashlib,io,json
from tempfile import TemporaryDirectory
from pathlib import Path
from zipfile import ZipFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase,override_settings
from django.urls import reverse
from workspace.tests import WorkspaceTests
from dqtech_apps.files.models import Attachment
from .models import ExternalPlatform


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'],STORAGES={
    'default':{'BACKEND':'django.core.files.storage.FileSystemStorage'},'staticfiles':{'BACKEND':'django.contrib.staticfiles.storage.StaticFilesStorage'}})
class IntegrationAndRecoveryTests(TestCase):
    setUp=WorkspaceTests.setUp
    req=WorkspaceTests.req

    def test_referral_redirect_preserves_query_and_adds_configured_code(self):
        platform=ExternalPlatform.objects.create(organisation=self.org,kind='shopping',name='Shopping',description='Separate',
            url='https://shop.example.com/catalog/?category=learning&ref=old',referral_parameter='ref',referral_value='DQTECH ONE')
        response=self.client.get(reverse('open_platform',args=[platform.pk]))
        self.assertEqual(response.status_code,302)
        self.assertEqual(response.url,'https://shop.example.com/catalog/?category=learning&ref=DQTECH+ONE')
        self.client.force_login(self.outsider)
        self.assertEqual(self.client.get(reverse('open_platform',args=[platform.pk])).status_code,404)

    def test_platform_without_destination_cannot_redirect(self):
        platform=ExternalPlatform.objects.create(organisation=self.org,kind='legacy',name='Legacy',description='Separate')
        self.assertEqual(self.client.get(reverse('open_platform',args=[platform.pk])).status_code,404)

    def test_snapshot_manifest_and_private_file(self):
        with TemporaryDirectory() as scratch:
            media=Path(scratch)/'media';output=Path(scratch)/'snapshot.zip'
            with override_settings(MEDIA_ROOT=media):
                attachment=Attachment.objects.create(organisation=self.org,request=self.req(),uploaded_by=self.owner,
                    file=SimpleUploadedFile('notes.txt',b'Private notes'),original_name='notes.txt',size=13)
                call_command('snapshot_workspace',output=str(output),stdout=io.StringIO())
                with ZipFile(output) as archive:
                    manifest=json.loads(archive.read('manifest.json'))
                    for name,digest in manifest['files'].items():
                        self.assertEqual(hashlib.sha256(archive.read(name)).hexdigest(),digest)
                    self.assertEqual(archive.read('media/'+attachment.file.name),b'Private notes')
                    self.assertIn('services.servicerequest',archive.read('dataset.json').decode())

    def test_snapshot_never_overwrites_an_existing_file(self):
        with TemporaryDirectory() as scratch:
            output=Path(scratch)/'existing.zip';output.write_bytes(b'keep')
            with self.assertRaises(CommandError):
                call_command('snapshot_workspace',output=str(output),stdout=io.StringIO())
            self.assertEqual(output.read_bytes(),b'keep')

    def test_restore_requires_explicit_isolated_database(self):
        with self.assertRaises(CommandError):
            call_command('restore_snapshot',input='missing.zip',media_root='unused',stdout=io.StringIO())
