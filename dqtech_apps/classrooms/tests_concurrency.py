from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from threading import Barrier
from unittest import skipUnless
from django.contrib.auth.models import User
from django.db import connection,connections
from django.test import TransactionTestCase,Client,override_settings
from django.urls import reverse
from django.utils import timezone
from dqtech_apps.organisations.models import Organisation,Membership
from dqtech_apps.classrooms.models import ClassroomSession,Booking
from dqtech_apps.academy.models import Course,Enrollment


@skipUnless(connection.vendor=='postgresql','Concurrent row locking requires PostgreSQL.')
@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class PostgreSQLReservationTests(TransactionTestCase):
    def setUp(self):
        self.org=Organisation.objects.create(name='Concurrent',slug='concurrent')
        self.users=[User.objects.create_user(f'person{i}',password='test-only') for i in range(2)]
        for user in self.users:
            Membership.objects.create(organisation=self.org,user=user,role='member')

    def session(self,capacity=1):
        start=timezone.now()+timedelta(days=2)
        return ClassroomSession.objects.create(organisation=self.org,title='Lab',host='Team',capacity=capacity,starts_at=start,ends_at=start+timedelta(hours=1))

    def simultaneous(self,jobs):
        barrier=Barrier(len(jobs))
        clients=[]
        for user,url in jobs:
            client=Client();client.force_login(user);clients.append((client,url))
        def submit(pair):
            try:
                barrier.wait(timeout=10)
                response=pair[0].post(pair[1])
                return response.status_code
            finally:
                connections.close_all()
        with ThreadPoolExecutor(max_workers=len(jobs)) as pool:
            self.assertEqual(list(pool.map(submit,clients)),[302]*len(jobs))

    def test_two_people_compete_for_last_seat(self):
        session=self.session()
        self.simultaneous([(user,reverse('book',args=[session.pk])) for user in self.users])
        self.assertEqual(Booking.objects.filter(session=session).count(),1)

    def test_one_person_cannot_book_overlapping_sessions_concurrently(self):
        sessions=[self.session(5),self.session(5)]
        self.simultaneous([(self.users[0],reverse('book',args=[session.pk])) for session in sessions])
        self.assertEqual(Booking.objects.filter(user=self.users[0]).count(),1)

    def test_two_people_compete_for_last_course_place(self):
        course=Course.objects.create(organisation=self.org,title='AI',category='AI',summary='Learn',instructor='Team',duration='Week',start_date=timezone.localdate(),capacity=1)
        self.simultaneous([(user,reverse('enroll',args=[course.pk])) for user in self.users])
        self.assertEqual(Enrollment.objects.filter(course=course).count(),1)
