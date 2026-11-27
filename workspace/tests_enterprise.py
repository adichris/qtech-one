from datetime import timedelta
from io import StringIO
from tempfile import TemporaryDirectory
from unittest.mock import patch
from django.contrib.auth.models import User
from django.core import signing, mail
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django_otp.oath import totp
from django_otp.plugins.otp_totp.models import TOTPDevice
from django_otp.plugins.otp_static.models import StaticDevice, StaticToken
from .tests import WorkspaceTests
from .models import (Organisation, Membership, ServiceRequest, Course, Enrollment, Lesson, LessonCompletion, Question,
    QuizAttempt, Certificate, RequestComment, Quote, StudyGroup, DiscussionPost, Attachment, Notification, Invitation,
    Booking, PriceListing, PriceObservation, PriceSource)


@override_settings(STORAGES={'default':{'BACKEND':'django.core.files.storage.FileSystemStorage'},'staticfiles':{'BACKEND':'django.contrib.staticfiles.storage.StaticFilesStorage'}},
    PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'],EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend')
class EnterpriseTests(TestCase):
    setUp=WorkspaceTests.setUp
    req=WorkspaceTests.req
    course=WorkspaceTests.course
    session=WorkspaceTests.session

    def lesson(self,course=None):
        course=course or self.course()
        return Lesson.objects.create(organisation=course.organisation,course=course,title='First lesson',body='Learning material')

    def question(self,course):
        return Question.objects.create(organisation=course.organisation,course=course,prompt='Which is correct?',option_a='Alpha',option_b='Beta',option_c='Gamma',correct_answer='b')

    def group(self,org=None):
        return StudyGroup.objects.create(organisation=org or self.org,title='Group',topic='AI',description='Study',meeting_note='Friday')

    def test_new_pages_render(self):
        course=self.course()
        Enrollment.objects.create(organisation=self.org,course=course,user=self.owner)
        lesson=self.lesson(course)
        self.question(course)
        group=self.group()
        session=self.session()
        req=self.req()
        cert=Certificate.objects.create(organisation=self.org,course=course,user=self.owner,recipient_name='Owner',course_title=course.title)
        listing=PriceListing.objects.create(organisation=self.org,product='PC',category='Laptop',vendor='Vendor',price=100,observed_at=timezone.now())
        for name,args in [('course_detail',[course.pk]),('lesson_detail',[lesson.pk]),('quiz',[course.pk]),('course_content',[course.pk,'lesson']),
            ('course_content',[course.pk,'question']),('certificate',[cert.pk]),('group_detail',[group.pk]),('quote_create',[req.pk]),
            ('notifications',[]),('profile',[]),('invite',[]),('attendance',[session.pk]),('price_sources',[]),('price_history',[listing.pk]),('activity',[]),('mfa_setup',[])]:
            with self.subTest(name=name):
                self.assertEqual(self.client.get(reverse(name,args=args)).status_code,200)

    def test_unenrolled_member_cannot_read_lessons(self):
        lesson=self.lesson()
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(reverse('lesson_detail',args=[lesson.pk])).status_code,403)
        self.assertEqual(self.client.post(reverse('lesson_detail',args=[lesson.pk])).status_code,403)

    def test_progress_quiz_and_certificate_end_to_end(self):
        course=self.course()
        lesson=self.lesson(course)
        question=self.question(course)
        Enrollment.objects.create(organisation=self.org,course=course,user=self.member)
        self.client.force_login(self.member)
        quiz_url=reverse('quiz',args=[course.pk])
        self.assertNotContains(self.client.get(quiz_url),'correct_answer')
        self.client.post(quiz_url,{str(question.pk):'a','score':'100'})
        self.assertEqual(QuizAttempt.objects.get().score,0)
        self.client.post(quiz_url,{str(question.pk):'b'})
        self.assertFalse(Certificate.objects.exists())
        self.client.post(reverse('lesson_detail',args=[lesson.pk]))
        self.assertEqual(Enrollment.objects.get().progress,100)
        self.assertEqual(Certificate.objects.count(),1)
        self.client.post(reverse('lesson_detail',args=[lesson.pk]))
        self.assertEqual(LessonCompletion.objects.count(),1)
        self.assertEqual(Certificate.objects.count(),1)
        cert=Certificate.objects.get()
        self.assertContains(self.client.get(reverse('certificate',args=[cert.pk])),'Certificate of completion')
        self.client.force_login(self.peer)
        self.assertEqual(self.client.get(reverse('certificate',args=[cert.pk])).status_code,404)

    def test_cannot_complete_draft_lesson_or_archived_course(self):
        course=self.course()
        lesson=self.lesson(course)
        Enrollment.objects.create(organisation=self.org,course=course,user=self.member)
        self.client.force_login(self.member)
        lesson.published=False
        lesson.save()
        self.assertEqual(self.client.post(reverse('lesson_detail',args=[lesson.pk])).status_code,404)
        course.archived=True
        course.save()
        self.assertEqual(self.client.get(reverse('course_detail',args=[course.pk])).status_code,404)
        self.assertEqual(self.client.post(reverse('enroll',args=[course.pk])).status_code,404)

    def test_quiz_requires_all_answers(self):
        course=self.course()
        self.question(course)
        Enrollment.objects.create(organisation=self.org,course=course,user=self.owner)
        self.assertEqual(self.client.post(reverse('quiz',args=[course.pk]),{}).status_code,200)
        self.assertEqual(QuizAttempt.objects.count(),0)

    def test_cross_org_course_and_lessons_denied(self):
        course=self.course(self.other)
        lesson=self.lesson(course)
        for name,args in [('course_detail',[course.pk]),('lesson_detail',[lesson.pk]),('course_content',[course.pk,'lesson']),('quiz',[course.pk])]:
            self.assertEqual(self.client.get(reverse(name,args=args)).status_code,404)

    def test_quote_acceptance_permission_expiry_and_single_decision(self):
        req=self.req(user=self.member)
        url=reverse('quote_create',args=[req.pk])
        data={'description':'Survey package','amount':'2000.00','currency':'GHS','valid_until':(timezone.localdate()+timedelta(days=7)).isoformat()}
        self.assertEqual(self.client.post(url,data).status_code,302)
        quote=Quote.objects.get()
        decision=reverse('quote_decide',args=[quote.pk])
        self.assertEqual(self.client.post(decision,{'decision':'accepted'}).status_code,404)
        self.client.force_login(self.member)
        self.client.post(decision,{'decision':'accepted'})
        quote.refresh_from_db()
        self.assertEqual(quote.status,'accepted')
        self.client.post(decision,{'decision':'declined'})
        quote.refresh_from_db()
        self.assertEqual(quote.status,'accepted')
        self.assertTrue(Notification.objects.filter(user=self.owner).exists())

    def test_expired_quote_cannot_be_accepted(self):
        req=self.req(user=self.member)
        quote=Quote.objects.create(organisation=self.org,request=req,created_by=self.owner,description='Expired',amount=10,valid_until=timezone.localdate()-timedelta(days=1))
        self.client.force_login(self.member)
        self.client.post(reverse('quote_decide',args=[quote.pk]),{'decision':'accepted'})
        quote.refresh_from_db()
        self.assertEqual(quote.status,'sent')

    def test_request_comments_scoped_and_notify_author(self):
        req=self.req(user=self.member)
        self.client.post(reverse('request_comment',args=[req.pk]),{'body':'Update ready'})
        self.assertEqual(RequestComment.objects.get().organisation,self.org)
        self.assertTrue(Notification.objects.filter(user=self.member).exists())
        self.client.force_login(self.peer)
        self.assertEqual(self.client.post(reverse('request_comment',args=[req.pk]),{'body':'Cannot access'}).status_code,404)

    def test_assignment_rejects_foreign_operator(self):
        req=self.req()
        other=Membership.objects.get(user=self.outsider)
        self.assertEqual(self.client.post(reverse('assign_request',args=[req.pk]),{'membership':other.pk}).status_code,404)

    def test_group_discussion_membership_and_moderation(self):
        group=self.group()
        self.client.force_login(self.member)
        url=reverse('group_detail',args=[group.pk])
        self.assertEqual(self.client.get(url).status_code,403)
        group.members.add(self.member)
        self.client.post(url,{'body':'A thoughtful question'})
        post=DiscussionPost.objects.get()
        self.assertContains(self.client.get(url),post.body)
        self.assertEqual(self.client.post(reverse('moderate_post',args=[post.pk])).status_code,403)
        self.client.force_login(self.owner)
        self.client.post(reverse('moderate_post',args=[post.pk]))
        self.assertNotContains(self.client.get(url),post.body)

    def test_private_file_upload_download_and_restrictions(self):
        req=self.req(user=self.member)
        self.client.force_login(self.member)
        with TemporaryDirectory() as media,override_settings(MEDIA_ROOT=media):
            file=SimpleUploadedFile('notes.txt',b'Private research notes',content_type='text/plain')
            self.client.post(reverse('upload',args=['request',req.pk]),{'file':file})
            attachment=Attachment.objects.get()
            url=reverse('download',args=[attachment.pk])
            response=self.client.get(url)
            self.assertEqual(b''.join(response.streaming_content),b'Private research notes')
            self.assertEqual(response['Content-Type'],'application/octet-stream')
            self.assertIn('attachment',response['Content-Disposition'])
            self.client.force_login(self.peer)
            self.assertEqual(self.client.get(url).status_code,404)
            self.client.force_login(self.member)
            unsafe=SimpleUploadedFile('payload.html',b'<script>bad</script>')
            self.client.post(reverse('upload',args=['request',req.pk]),{'file':unsafe})
            self.assertEqual(Attachment.objects.count(),1)

    def test_invitation_acceptance_is_single_use_and_scoped(self):
        self.client.post('/team/invite/',{'email':'new@example.com','role':'staff'})
        invite=Invitation.objects.get()
        token=signing.dumps(str(invite.pk),salt='dqtech.invitation')
        url=reverse('accept_invite',args=[token])
        self.client.logout()
        data={'username':'newuser','first_name':'New','last_name':'Colleague','password1':'Unique-Test-Phrase-8294','password2':'Unique-Test-Phrase-8294'}
        self.assertEqual(self.client.post(url,data).status_code,302)
        user=User.objects.get(username='newuser')
        member=Membership.objects.get(user=user)
        self.assertEqual((member.organisation,member.role),(self.org,'staff'))
        self.assertEqual(self.client.post(url,data).status_code,404)

    def test_invitation_cannot_restore_disabled_membership(self):
        self.member.email='member@example.com'
        self.member.save()
        Membership.objects.filter(user=self.member).update(active=False)
        invite=Invitation.objects.create(organisation=self.org,email=self.member.email,role='manager',invited_by=self.owner)
        token=signing.dumps(str(invite.pk),salt='dqtech.invitation')
        self.client.force_login(self.member)
        self.assertEqual(self.client.post(reverse('accept_invite',args=[token])).status_code,403)

    def test_invitation_revoked_and_expired(self):
        invite=Invitation.objects.create(organisation=self.org,email='new@example.com',role='member',invited_by=self.owner)
        with patch('django.core.signing.time.time',return_value=timezone.now().timestamp()-8*86400):
            token=signing.dumps(str(invite.pk),salt='dqtech.invitation')
        self.assertEqual(self.client.get(reverse('accept_invite',args=[token])).status_code,400)
        invite.revoked=True
        invite.save()
        token=signing.dumps(str(invite.pk),salt='dqtech.invitation')
        self.assertEqual(self.client.get(reverse('accept_invite',args=[token])).status_code,404)

    def test_manager_cannot_invite_another_manager(self):
        Membership.objects.filter(user=self.owner).update(role='manager')
        self.client.post('/team/invite/',{'email':'new@example.com','role':'manager'})
        self.assertFalse(Invitation.objects.exists())

    def test_notifications_private_and_mark_read(self):
        Notification.objects.create(organisation=self.org,user=self.member,title='Private update')
        self.assertNotContains(self.client.get('/notifications/'),'Private update')
        self.client.post('/notifications/')
        self.assertFalse(Notification.objects.get().read)

    def test_tenant_model_rejects_cross_organisation_parent(self):
        with self.assertRaises(ValidationError):
            Lesson.objects.create(organisation=self.org,course=self.course(self.other),title='Invalid',body='Invalid')

    def test_session_cancellation_notifies_and_prevents_booking(self):
        session=self.session()
        Booking.objects.create(organisation=self.org,session=session,user=self.member)
        self.client.post(reverse('archive_content',args=['session',session.pk]))
        self.assertTrue(Notification.objects.filter(user=self.member).exists())
        self.client.force_login(self.peer)
        self.assertEqual(self.client.post(reverse('book',args=[session.pk])).status_code,404)

    def test_attendance_requires_operator(self):
        session=self.session()
        booking=Booking.objects.create(organisation=self.org,session=session,user=self.member)
        url=reverse('attendance',args=[session.pk])
        self.client.post(url,{'booking':booking.pk,'attended':'yes'})
        booking.refresh_from_db()
        self.assertTrue(booking.attended)
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(url).status_code,403)

    def test_export_tenant_scoping_and_formula_neutralization(self):
        req=self.req()
        req.title='=DANGEROUS()'
        req.save()
        other=self.req(self.other,self.outsider)
        response=self.client.get('/requests/export/')
        self.assertContains(response,"'=DANGEROUS()")
        self.assertNotContains(response,str(other.pk))

    def test_password_reset_email_and_non_enumeration(self):
        self.member.email='member@example.com'
        self.member.save()
        self.client.logout()
        response=self.client.post('/accounts/password-reset/',{'email':'member@example.com'})
        self.assertRedirects(response,'/accounts/password-reset/done/')
        self.assertEqual(len(mail.outbox),1)
        self.assertIn('/accounts/reset/',mail.outbox[0].body)
        unknown=self.client.post('/accounts/password-reset/',{'email':'missing@example.com'})
        self.assertEqual(unknown.url,response.url)
        self.assertEqual(len(mail.outbox),1)

    def test_authentication_request_rate_limit(self):
        self.client.logout()
        for _ in range(20):
            response=self.client.post('/accounts/login/',{'username':'missing','password':'wrong'})
            self.assertEqual(response.status_code,200)
        self.assertEqual(self.client.post('/accounts/login/',{}).status_code,429)

    def test_two_factor_setup_challenge_and_single_use_recovery(self):
        response=self.client.post('/accounts/mfa/setup/',{'password':'test-only-password-812'})
        self.assertEqual(response.status_code,200)
        device=TOTPDevice.objects.get(user=self.owner)
        code=str(totp(device.bin_key,step=device.step,t0=device.t0,digits=device.digits)).zfill(6)
        self.client.post('/accounts/mfa/setup/',{'token':code})
        device.refresh_from_db()
        self.assertTrue(device.confirmed)
        self.assertEqual(StaticToken.objects.count(),8)
        self.client.logout()
        self.client.force_login(self.owner)
        self.assertRedirects(self.client.get('/workspace/'),'/accounts/mfa/verify/?next=%2Fworkspace%2F',fetch_redirect_response=False)
        recovery=StaticToken.objects.first().token
        self.client.post('/accounts/mfa/verify/',{'device':'recovery','token':recovery,'next':'https://malicious.example'})
        self.assertEqual(self.client.get('/workspace/').status_code,200)
        self.assertFalse(StaticToken.objects.filter(token=recovery).exists())

    def test_two_factor_cannot_be_disabled_with_password_only(self):
        TOTPDevice.objects.create(user=self.owner,confirmed=True)
        self.assertEqual(self.client.post('/accounts/mfa/disable/',{'password':'test-only-password-812'}).status_code,403)

    def test_ready_endpoint(self):
        self.assertEqual(self.client.get('/ready/').json(),{'status':'ready'})

    @override_settings(PRICE_SOURCE_HOSTS=['shop.example'])
    def test_scraper_rejects_unapproved_and_private_destinations(self):
        from .scraping import validated_destination
        for url in ['http://shop.example/','https://evil.example/','https://shop.example:8443/','https://user:password@shop.example/']:
            with self.assertRaises(ValueError):
                validated_destination(url,resolve=False)
        with patch('dqtech_apps.directory.ingestion.socket.getaddrinfo',return_value=[(2,1,6,'',('127.0.0.1',443))]):
            with self.assertRaises(ValueError):
                validated_destination('https://shop.example/')

    def test_jsonld_parser_and_price_refresh_history(self):
        from .scraping import products_from_html
        html='<script type="application/ld+json">{"@type":"Product","name":"Laptop","offers":{"price":"2999.99","priceCurrency":"GHS"}}</script>'
        rows=products_from_html(html,'Vendor')
        self.assertEqual(len(rows),1)
        source=PriceSource.objects.create(organisation=self.org,name='Vendor',url='https://shop.example/laptop',enabled=True)
        with patch('workspace.management.commands.refresh_prices.read_source',return_value=rows):
            call_command('refresh_prices',stdout=StringIO())
            call_command('refresh_prices',stdout=StringIO())
        self.assertEqual(PriceListing.objects.count(),1)
        self.assertEqual(PriceObservation.objects.count(),2)
        source.refresh_from_db()
        self.assertEqual(source.last_error,'')
        with patch('workspace.management.commands.refresh_prices.read_source',side_effect=ValueError('Unavailable')):
            call_command('refresh_prices',stdout=StringIO(),stderr=StringIO())
        source.refresh_from_db()
        self.assertEqual(source.last_error,'Unavailable')
        self.assertEqual(PriceListing.objects.count(),1)

    def test_robots_policy_blocks_fetch(self):
        from .scraping import read_source
        source=PriceSource(organisation=self.org,name='Vendor',url='https://shop.example/blocked')
        with override_settings(PRICE_SOURCE_HOSTS=['shop.example']),patch('dqtech_apps.directory.ingestion.fetch_public',return_value='User-agent: *\nDisallow: /blocked') as fetch:
            with self.assertRaises(ValueError):
                read_source(source)
            self.assertEqual(fetch.call_count,1)
