from datetime import timedelta
from django.test import TestCase, Client, override_settings
from django.contrib.auth.models import User
from django.utils import timezone
from django.urls import reverse
from .models import (Organisation, Membership, ServiceRequest, Course, Enrollment, StudyGroup,
    ClassroomSession, Booking, PriceListing, ExternalPlatform, AuditEvent)


@override_settings(STORAGES={'staticfiles': {'BACKEND': 'django.contrib.staticfiles.storage.StaticFilesStorage'}}, PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class WorkspaceTests(TestCase):
    def setUp(self):
        self.org = Organisation.objects.create(name='Alpha', slug='alpha')
        self.other = Organisation.objects.create(name='Beta', slug='beta')
        self.owner = User.objects.create_user('owner', password='test-only-password-812')
        self.member = User.objects.create_user('member', password='test-only-password-812')
        self.peer = User.objects.create_user('peer', password='test-only-password-812')
        self.outsider = User.objects.create_user('outsider', password='test-only-password-812')
        for user, org, role in [(self.owner,self.org,'owner'),(self.member,self.org,'member'),(self.peer,self.org,'member'),(self.outsider,self.other,'owner')]:
            Membership.objects.create(user=user, organisation=org, role=role)
        self.client.force_login(self.owner)

    def req(self, org=None, user=None):
        return ServiceRequest.objects.create(organisation=org or self.org, created_by=user or self.owner,
            title='Private request', service='drone', description='Survey support')

    def course(self, org=None):
        return Course.objects.create(organisation=org or self.org, title='Python', category='Digital', summary='Learn',
            instructor='Teacher', duration='3 weeks', start_date=timezone.localdate(), capacity=1)

    def session(self, org=None):
        start = timezone.now() + timedelta(days=1)
        return ClassroomSession.objects.create(organisation=org or self.org, title='Lab', host='Teacher', starts_at=start,
            ends_at=start+timedelta(hours=2), capacity=1)

    def test_anonymous_requires_login(self):
        self.client.logout()
        self.assertContains(self.client.get('/'), 'Request work')  # public website for visitors
        self.assertRedirects(self.client.get('/requests/'), '/accounts/login/?next=/requests/', fetch_redirect_response=False)

    def test_all_workspace_pages_render(self):
        self.req()
        self.course()
        self.session()
        for url in ['/workspace/', '/requests/', '/requests/new/', '/academy/', '/study/', '/classroom/', '/directory/', '/platforms/', '/team/', '/search/?q=Python', '/create/course/', '/create/session/', '/create/group/', '/create/listing/']:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_cross_org_requests_are_inaccessible(self):
        obj = self.req(self.other, self.outsider)
        url = reverse('request_detail', args=[obj.pk])
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, {'status':'review'}).status_code, 404)
        self.assertNotContains(self.client.get('/requests/'), obj.pk)

    def test_members_only_see_own_requests(self):
        obj = self.req()
        own = self.req(user=self.member)
        self.client.force_login(self.member)
        self.assertEqual(self.client.get(reverse('request_detail', args=[obj.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse('request_detail', args=[own.pk])).status_code, 200)
        self.assertEqual(self.client.post(reverse('request_detail', args=[own.pk]), {'status':'review'}).status_code, 403)

    def test_forged_org_and_status_are_ignored(self):
        self.client.force_login(self.member)
        response = self.client.post('/requests/new/', {'title':'Survey', 'service':'drone', 'description':'Need help',
            'organisation':self.other.pk, 'created_by':self.outsider.pk, 'status':'done'})
        self.assertEqual(response.status_code, 302)
        obj = ServiceRequest.objects.get(title='Survey')
        self.assertEqual((obj.organisation, obj.created_by, obj.status), (self.org, self.member, 'new'))
        self.assertTrue(AuditEvent.objects.filter(organisation=self.org, actor=self.member).exists())

    def test_status_workflow_and_terminal_state(self):
        obj = self.req()
        url = reverse('request_detail', args=[obj.pk])
        self.client.post(url, {'status':'done'})
        obj.refresh_from_db()
        self.assertEqual(obj.status, 'new')
        for status in ['review','active','done']:
            self.client.post(url, {'status':status})
            obj.refresh_from_db()
            self.assertEqual(obj.status,status)
        self.client.post(url, {'status':'active'})
        obj.refresh_from_db()
        self.assertEqual(obj.status,'done')

    def test_enrollment_capacity_idempotence_and_isolation(self):
        course = self.course()
        url = reverse('enroll', args=[course.pk])
        self.client.post(url)
        self.client.post(url)
        self.assertEqual(Enrollment.objects.count(),1)
        self.client.force_login(self.member)
        self.client.post(url)
        self.assertEqual(Enrollment.objects.count(),1)
        foreign = self.course(self.other)
        self.assertEqual(self.client.post(reverse('enroll', args=[foreign.pk])).status_code,404)

    def test_booking_capacity_cancel_and_past(self):
        session = self.session()
        url = reverse('book', args=[session.pk])
        self.client.post(url)
        self.client.force_login(self.member)
        self.client.post(url)
        self.assertEqual(Booking.objects.count(),1)
        self.client.force_login(self.owner)
        self.client.post(url)
        self.assertEqual(Booking.objects.count(),0)
        session.starts_at = timezone.now() - timedelta(hours=2)
        session.ends_at = timezone.now() - timedelta(hours=1)
        session.save()
        self.client.post(url)
        self.assertEqual(Booking.objects.count(),0)

    def test_overlapping_reservations_are_rejected(self):
        first, second = self.session(), self.session()
        self.client.post(reverse('book',args=[first.pk]))
        self.client.post(reverse('book',args=[second.pk]))
        self.assertEqual(Booking.objects.count(),1)

    def test_cross_org_mutations_blocked(self):
        course, session = self.course(self.other), self.session(self.other)
        group = StudyGroup.objects.create(organisation=self.other, title='Other group',topic='Private',description='Private',meeting_note='Later')
        platform = ExternalPlatform.objects.create(organisation=self.other,kind='legacy',name='Private',description='Private')
        for name, pk in [('enroll', course.pk),('book',session.pk),('join_group',group.pk),('platform_edit',platform.pk)]:
            with self.subTest(name=name):
                self.assertEqual(self.client.post(reverse(name,args=[pk])).status_code,404)

    def test_members_cannot_manage_content_or_roles(self):
        self.client.force_login(self.member)
        for url in ['/team/', '/create/course/', '/create/session/', '/create/listing/', '/create/group/']:
            self.assertEqual(self.client.get(url).status_code,403)
        member = Membership.objects.get(user=self.owner)
        self.assertEqual(self.client.post(reverse('member_role',args=[member.pk]),{'role':'member'}).status_code,403)

    def test_owner_cannot_remove_last_owner(self):
        member = Membership.objects.get(user=self.owner)
        self.client.post(reverse('member_role',args=[member.pk]),{'role':'member'})
        member.refresh_from_db()
        self.assertEqual(member.role,'owner')

    def test_switch_org_checks_membership_and_active_state(self):
        self.assertEqual(self.client.post('/organisation/switch/',{'organisation_id':self.other.pk}).status_code,404)
        membership = Membership.objects.create(user=self.owner,organisation=self.other,role='member')
        self.assertEqual(self.client.post('/organisation/switch/',{'organisation_id':self.other.pk}).status_code,302)
        self.assertContains(self.client.get('/workspace/'), 'Beta')
        membership.active=False
        membership.save()
        self.assertEqual(self.client.get('/workspace/').status_code,403)

    def test_csrf_enforced(self):
        client=Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        self.assertEqual(client.post('/requests/new/',{'title':'Forged'}).status_code,403)

    def test_search_does_not_leak_other_organisation(self):
        self.course(self.other)
        self.req(self.other,self.outsider)
        response=self.client.get('/search/?q=Python')
        self.assertContains(response,'No matching courses.')

    def test_inactive_membership_denied(self):
        Membership.objects.filter(user=self.owner).update(active=False)
        self.assertEqual(self.client.get('/workspace/').status_code,403)

    def test_session_form_rejects_negative_duration(self):
        from .forms import SessionForm
        form=SessionForm({'title':'Bad', 'venue':'Hall', 'starts_at':'2027-01-01T14:00', 'ends_at':'2027-01-01T13:00','capacity':5,'host':'Host'})
        self.assertFalse(form.is_valid())

    def test_platform_rejects_non_https(self):
        from .forms import PlatformForm
        form=PlatformForm({'name':'Legacy','description':'External','url':'http://example.com'})
        self.assertFalse(form.is_valid())

    def test_htmx_filter_returns_rows(self):
        obj=self.req()
        response=self.client.get('/requests/?status=new',HTTP_HX_REQUEST='true')
        self.assertContains(response,obj.title)
        self.assertNotContains(response,'<!doctype')

    def test_actions_require_post(self):
        course=self.course()
        self.assertEqual(self.client.get(reverse('enroll',args=[course.pk])).status_code,405)

    def test_escaped_request_content(self):
        obj=self.req()
        obj.description='<script>alert(1)</script>'
        obj.save()
        response=self.client.get(reverse('request_detail',args=[obj.pk]))
        self.assertContains(response,'&lt;script&gt;')
        self.assertNotContains(response,'<script>alert(1)</script>')

    def test_admin_is_platform_superuser_only(self):
        from .admin import PlatformAdmin
        from django.contrib.admin.sites import AdminSite
        from django.test import RequestFactory
        req=RequestFactory().get('/admin/')
        req.user=self.owner
        self.owner.is_staff=True
        self.assertFalse(PlatformAdmin(Course,AdminSite()).has_view_permission(req))
