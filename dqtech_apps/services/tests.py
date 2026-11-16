from datetime import timedelta
from tempfile import TemporaryDirectory
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase,override_settings
from django.urls import reverse
from django.utils import timezone
from workspace.tests import WorkspaceTests
from dqtech_apps.files.models import Attachment
from .models import ServiceBrief,Milestone,Deliverable,Quote


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'],STORAGES={
    'default':{'BACKEND':'django.core.files.storage.FileSystemStorage'},'staticfiles':{'BACKEND':'django.contrib.staticfiles.storage.StaticFilesStorage'}})
class ServiceOperationsTests(TestCase):
    setUp=WorkspaceTests.setUp
    req=WorkspaceTests.req

    def test_brief_is_service_specific_and_scoped(self):
        obj=self.req()
        url=reverse('service_brief',args=[obj.pk])
        self.client.post(url,{'work_type':'survey','objectives':'Map the campus','delivery_format':'Orthomosaic'})
        self.assertEqual(ServiceBrief.objects.get().work_type,'survey')
        self.client.post(url,{'work_type':'data_analysis','objectives':'Wrong service'})
        self.assertEqual(ServiceBrief.objects.get().work_type,'survey')
        other=self.req(self.other,self.outsider)
        self.assertEqual(self.client.get(reverse('service_brief',args=[other.pk])).status_code,404)
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(url).status_code,403)

    def test_milestones_schedule_transitions_and_completion_gate(self):
        obj=self.req()
        obj.status='active';obj.save()
        self.client.post(reverse('milestone_create',args=[obj.pk]),{'title':'Site capture','description':'Capture imagery',
            'due_at':(timezone.now()+timedelta(days=2)).strftime('%Y-%m-%dT%H:%M'),'assigned_to':self.owner.pk})
        milestone=Milestone.objects.get()
        url=reverse('milestone_status',args=[milestone.pk])
        self.assertEqual(self.client.post(url,{'status':'done'}).status_code,400)
        self.client.post(reverse('request_detail',args=[obj.pk]),{'status':'done'})
        obj.refresh_from_db();self.assertEqual(obj.status,'active')
        self.client.post(url,{'status':'active'});self.client.post(url,{'status':'done'})
        milestone.refresh_from_db();self.assertIsNotNone(milestone.completed_at)
        self.client.post(reverse('request_detail',args=[obj.pk]),{'status':'done'})
        obj.refresh_from_db();self.assertEqual(obj.status,'done')

    def test_milestone_rejects_foreign_assignee(self):
        obj=self.req()
        response=self.client.post(reverse('milestone_create',args=[obj.pk]),{'title':'Site capture',
            'due_at':(timezone.now()+timedelta(days=2)).strftime('%Y-%m-%dT%H:%M'),'assigned_to':self.outsider.pk})
        self.assertEqual(response.status_code,200)
        self.assertFalse(Milestone.objects.exists())

    def test_quote_revision_preserves_history_and_blocks_old_acceptance(self):
        obj=self.req(user=self.member)
        quote=Quote.objects.create(organisation=self.org,request=obj,description='Version one',amount=100,currency='GHS',
            valid_until=timezone.localdate()+timedelta(days=7),created_by=self.owner)
        self.client.post(reverse('quote_revise',args=[quote.pk]),{'description':'Version two','amount':'150.00','currency':'GHS','valid_until':(timezone.localdate()+timedelta(days=7)).isoformat()})
        revised=Quote.objects.get(supersedes=quote)
        quote.refresh_from_db()
        self.assertEqual((quote.amount,quote.status,revised.revision),(100,'superseded',2))
        self.client.force_login(self.member)
        self.client.post(reverse('quote_decide',args=[quote.pk]),{'decision':'accepted'})
        quote.refresh_from_db();self.assertEqual(quote.status,'superseded')
        self.client.post(reverse('quote_decide',args=[revised.pk]),{'decision':'accepted'})
        revised.refresh_from_db();self.assertEqual(revised.status,'accepted')

    def test_deliverable_approval_change_request_and_new_version(self):
        obj=self.req(user=self.member);obj.status='active';obj.save()
        with TemporaryDirectory() as media,override_settings(MEDIA_ROOT=media):
            first=Attachment.objects.create(organisation=self.org,request=obj,uploaded_by=self.owner,file=SimpleUploadedFile('v1.txt',b'First'),original_name='v1.txt',size=5)
            url=reverse('deliverable_submit',args=[obj.pk])
            self.client.post(url,{'title':'Survey output','attachment':first.pk,'notes':'First version'})
            deliverable=Deliverable.objects.get()
            self.client.force_login(self.peer)
            self.assertEqual(self.client.get(reverse('deliverable_review',args=[deliverable.pk])).status_code,404)
            self.client.force_login(self.member)
            self.client.post(reverse('deliverable_review',args=[deliverable.pk]),{'decision':'changes','review_notes':'Add labels'})
            deliverable.refresh_from_db();self.assertEqual(deliverable.status,'changes')
            self.client.force_login(self.owner)
            second=Attachment.objects.create(organisation=self.org,request=obj,uploaded_by=self.owner,file=SimpleUploadedFile('v2.txt',b'Second'),original_name='v2.txt',size=6)
            self.client.post(url,{'title':'Survey output v2','attachment':second.pk,'supersedes':deliverable.pk})
            revised=Deliverable.objects.get(supersedes=deliverable)
            deliverable.refresh_from_db();self.assertEqual(deliverable.status,'superseded')
            self.client.post(reverse('request_detail',args=[obj.pk]),{'status':'done'})
            obj.refresh_from_db();self.assertEqual(obj.status,'active')
            self.client.force_login(self.member)
            self.client.post(reverse('deliverable_review',args=[revised.pk]),{'decision':'accepted'})
            self.client.force_login(self.owner)
            self.client.post(reverse('request_detail',args=[obj.pk]),{'status':'done'})
            obj.refresh_from_db();self.assertEqual(obj.status,'done')

    def test_project_page_and_non_operator_restrictions(self):
        obj=self.req(user=self.member)
        self.assertEqual(self.client.get(reverse('service_project',args=[obj.pk])).status_code,200)
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(reverse('service_project',args=[obj.pk])).status_code,200)
        for name in ['milestone_create','deliverable_submit','quote_create']:
            self.assertEqual(self.client.get(reverse(name,args=[obj.pk])).status_code,403)

    def test_quote_revision_renders_iso_date_for_native_browser_input(self):
        obj=self.req()
        valid_until=timezone.localdate()+timedelta(days=7)
        quote=Quote.objects.create(organisation=self.org,request=obj,description='Initial scope',amount=100,
            valid_until=valid_until,created_by=self.owner)
        response=self.client.get(reverse('quote_revise',args=[quote.pk]))
        self.assertContains(response,f'value="{valid_until.isoformat()}"')
