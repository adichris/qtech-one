from datetime import timedelta
from unittest.mock import patch, MagicMock
from django.core.management import call_command
from django.core import mail
from django.contrib.auth.tokens import default_token_generator
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.encoding import force_bytes
from django.utils.http import urlsafe_base64_encode
from .tests import WorkspaceTests
from .models import Membership, Course, Enrollment, PriceSource, PriceListing, PriceObservation, Booking


@override_settings(STORAGES={'staticfiles':{'BACKEND':'django.contrib.staticfiles.storage.StaticFilesStorage'}},PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class ReleaseTests(TestCase):
    setUp=WorkspaceTests.setUp
    course=WorkspaceTests.course
    session=WorkspaceTests.session

    def test_suspension_revokes_workspace_access(self):
        member=Membership.objects.get(user=self.member)
        self.client.post(reverse('member_active',args=[member.pk]))
        member.refresh_from_db()
        self.assertFalse(member.active)
        self.client.force_login(self.member)
        self.assertEqual(self.client.get('/workspace/').status_code,403)

    def test_self_suspension_is_rejected(self):
        member=Membership.objects.get(user=self.owner)
        self.client.post(reverse('member_active',args=[member.pk]))
        member.refresh_from_db()
        self.assertTrue(member.active)

    def test_foreign_membership_cannot_be_suspended(self):
        member=Membership.objects.get(user=self.outsider)
        self.assertEqual(self.client.post(reverse('member_active',args=[member.pk])).status_code,404)

    def test_course_capacity_cannot_drop_below_enrolments(self):
        course=self.course()
        Enrollment.objects.create(organisation=self.org,course=course,user=self.member)
        Enrollment.objects.create(organisation=self.org,course=course,user=self.owner)
        response=self.client.post(reverse('content_edit',args=['course',course.pk]),{
            'title':'Python','category':'Digital','summary':'Learn','instructor':'Teacher','duration':'3 weeks',
            'start_date':timezone.localdate().isoformat(),'capacity':1,'published':'on'})
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'Capacity cannot be below')

    def test_reserved_session_time_cannot_be_changed(self):
        session=self.session()
        Booking.objects.create(organisation=self.org,session=session,user=self.member)
        response=self.client.post(reverse('content_edit',args=['session',session.pk]),{'title':session.title,'venue':session.venue,
            'starts_at':(session.starts_at+timedelta(days=1)).strftime('%Y-%m-%dT%H:%M'),
            'ends_at':(session.ends_at+timedelta(days=1)).strftime('%Y-%m-%dT%H:%M'),'capacity':2,'host':session.host})
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'Cancel and replace sessions')

    def test_listing_edit_records_price_history(self):
        listing=PriceListing.objects.create(organisation=self.org,product='Laptop',category='PC',vendor='Vendor',price=20,observed_at=timezone.now())
        self.client.post(reverse('content_edit',args=['listing',listing.pk]),{'product':'Laptop','category':'PC','vendor':'Vendor','price':'25.00','currency':'GHS','observed_at':timezone.now().strftime('%Y-%m-%dT%H:%M'),'source_url':''})
        self.assertEqual(PriceObservation.objects.get().price,25)

    @override_settings(PRICE_SOURCE_HOSTS=['shop.example'])
    def test_duplicate_price_source_is_a_form_error(self):
        PriceSource.objects.create(organisation=self.org,name='Vendor',url='https://shop.example/laptop')
        response=self.client.post('/directory/sources/',{'name':'Vendor','url':'https://shop.example/laptop','enabled':'on'})
        self.assertEqual(response.status_code,200)
        self.assertContains(response,'already configured')
        self.assertEqual(PriceSource.objects.count(),1)

    def test_readiness_returns_503_on_database_failure(self):
        with patch('config.urls.connection.cursor',side_effect=RuntimeError('Database offline')):
            response=self.client.get('/ready/')
        self.assertEqual(response.status_code,503)
        self.assertNotContains(response,'Database offline',status_code=503)

    def test_password_reset_confirm_changes_password(self):
        self.client.logout()
        token=default_token_generator.make_token(self.member)
        uid=urlsafe_base64_encode(force_bytes(self.member.pk))
        response=self.client.get(reverse('password_reset_confirm',kwargs={'uidb64':uid,'token':token}))
        self.assertEqual(response.status_code,302)
        response=self.client.post(response.url,{'new_password1':'New-Different-Phrase-2859','new_password2':'New-Different-Phrase-2859'})
        self.assertEqual(response.status_code,302)
        self.member.refresh_from_db()
        self.assertTrue(self.member.check_password('New-Different-Phrase-2859'))

    @override_settings(PRICE_SOURCE_HOSTS=['shop.example'])
    def test_price_fetch_rejects_redirect_and_oversize(self):
        from .scraping import fetch_public,MAX_BYTES
        with patch('dqtech_apps.directory.ingestion.validated_destination') as destination,patch('dqtech_apps.directory.ingestion.PinnedHTTPSConnection') as connection:
            from urllib.parse import urlsplit
            destination.return_value=(urlsplit('https://shop.example/'),'shop.example',['8.8.8.8'])
            response=connection.return_value.getresponse.return_value
            response.status=302
            with self.assertRaises(ValueError):
                fetch_public('https://shop.example/')
            response.status=200
            response.getheader.return_value='identity'
            response.read.return_value=b'x'*(MAX_BYTES+1)
            with self.assertRaises(ValueError):
                fetch_public('https://shop.example/')
