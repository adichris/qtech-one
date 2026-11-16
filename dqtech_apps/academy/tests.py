from tempfile import TemporaryDirectory
from django.core import signing
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase,override_settings
from django.urls import reverse
from workspace.tests import WorkspaceTests
from dqtech_apps.organisations.models import Membership
from dqtech_apps.files.models import Attachment
from .models import Course,Lesson,Enrollment,Certificate,CourseResource


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'],STORAGES={
    'default':{'BACKEND':'django.core.files.storage.FileSystemStorage'},'staticfiles':{'BACKEND':'django.contrib.staticfiles.storage.StaticFilesStorage'}})
class AcademyOperationsTests(TestCase):
    setUp=WorkspaceTests.setUp
    course=WorkspaceTests.course

    def test_instructor_can_manage_assigned_course_only(self):
        Membership.objects.filter(user=self.member).update(role='staff')
        own=self.course();own.lead_instructor=self.member;own.published=False;own.save()
        other=self.course()
        self.client.force_login(self.member)
        url=reverse('course_content',args=[own.pk,'lesson'])
        self.assertEqual(self.client.get(url).status_code,200)
        self.client.post(url,{'title':'Instructor material','body':'Learn this','position':'1','published':'on'})
        self.assertEqual(Lesson.objects.get().course,own)
        self.assertEqual(self.client.get(reverse('course_content',args=[other.pk,'lesson'])).status_code,403)
        self.assertEqual(self.client.get(reverse('learner_report',args=[other.pk])).status_code,403)

    def test_course_editor_scopes_instructor_choices(self):
        course=self.course()
        response=self.client.get(reverse('content_edit',args=['course',course.pk]))
        self.assertContains(response,self.owner.username)
        self.assertNotContains(response,f'value="{self.outsider.pk}"')

    def test_resources_and_private_course_files_require_enrolment(self):
        course=self.course()
        resource=CourseResource.objects.create(organisation=self.org,course=course,title='Workbook',url='https://example.com/workbook')
        with TemporaryDirectory() as media,override_settings(MEDIA_ROOT=media):
            file=Attachment.objects.create(organisation=self.org,course=course,uploaded_by=self.owner,file=SimpleUploadedFile('workbook.txt',b'Workbook'),original_name='workbook.txt',size=8)
            url=reverse('download',args=[file.pk])
            self.client.force_login(self.member)
            self.assertEqual(self.client.get(url).status_code,403)
            self.assertNotContains(self.client.get(reverse('course_detail',args=[course.pk])),'https://example.com/workbook')
            Enrollment.objects.create(organisation=self.org,course=course,user=self.member)
            response=self.client.get(url)
            self.assertEqual(b''.join(response.streaming_content),b'Workbook')
            self.assertContains(self.client.get(reverse('course_detail',args=[course.pk])),resource.url)

    def test_course_reporting_and_certificate_revocation(self):
        course=self.course()
        Enrollment.objects.create(organisation=self.org,course=course,user=self.member)
        cert=Certificate.objects.create(organisation=self.org,course=course,user=self.member,recipient_name='Learner',course_title=course.title)
        token=signing.dumps(str(cert.pk),salt='dqtech.certificate')
        url=reverse('certificate_verify',args=[token])
        self.assertContains(self.client.get(reverse('learner_report',args=[course.pk])),self.member.username)
        self.client.post(reverse('certificate_revoke',args=[cert.pk]))
        self.client.logout()
        self.assertContains(self.client.get(url),'Certificate revoked')
        self.assertEqual(self.client.get(reverse('certificate_verify',args=[token+'tampered'])).status_code,400)

    def test_instructor_assignment_does_not_grant_organisation_management(self):
        Membership.objects.filter(user=self.member).update(role='staff')
        course=self.course();course.lead_instructor=self.member;course.save()
        self.client.force_login(self.member)
        response=self.client.get(reverse('course_detail',args=[course.pk]))
        self.assertContains(response,'View learner report')
        self.assertNotContains(response,'href="/team/"')
        self.assertEqual(self.client.get('/team/').status_code,403)
