from datetime import timedelta
from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from workspace.models import Membership, Course, Lesson, Question, PriceListing, PriceObservation, ServiceRequest, RequestComment, Quote, Notification


class Command(BaseCommand):
    help='Add demonstration lessons, an assessment, price history, and request collaboration to the demo workspace.'

    @transaction.atomic
    def handle(self,*args,**options):
        if not settings.DEBUG:
            raise CommandError('Demo upgrades are only permitted in debug mode.')
        user=User.objects.filter(username='demo').first()
        if not user:
            raise CommandError('Run seed_demo first.')
        org=Membership.objects.get(user=user,organisation__slug='dqtech-demo').organisation
        for course in Course.objects.for_org(org):
            for pos,title,body in [
                (1,'Start with a clear objective','Choose one practical problem from your work or studies. Write down what success would look like, who benefits, and which constraints you need to respect.\n\nActivity: describe your objective in three sentences. List the information you need before choosing a tool.'),
                (2,'Evaluate and improve your workflow','Build a small first version of your workflow. Test it against a realistic example and check the output against an independent source.\n\nKeep sensitive information private and record where human review is needed. Improve one step at a time.\n\nActivity: compare the first result with your objective and describe one improvement.')]:
                Lesson.objects.get_or_create(organisation=org,course=course,position=pos,defaults={'title':title,'body':body})
            Question.objects.get_or_create(organisation=org,course=course,prompt='What is the best first step when designing a new digital workflow?',defaults={'option_a':'Choose the most expensive tool','option_b':'Define a clear objective and constraints','option_c':'Skip validation to save time','correct_answer':'b'})
        now=timezone.now()
        for listing in PriceListing.objects.for_org(org):
            PriceObservation.objects.get_or_create(organisation=org,listing=listing,observed_at=listing.observed_at,defaults={'price':listing.price})
        req=ServiceRequest.objects.for_org(org).filter(service='drone').first()
        if req:
            RequestComment.objects.get_or_create(organisation=org,request=req,author=user,body='Demo update: share the survey boundary and preferred delivery format here. Attachments stay private to this request.')
            Quote.objects.get_or_create(organisation=org,request=req,created_by=user,description='Demonstration quotation only: aerial survey planning and deliverable review.',defaults={'amount':'1500.00','currency':'GHS','valid_until':now.date()+timedelta(days=14)})
        Notification.objects.get_or_create(organisation=org,user=user,title='Your expanded workspace is ready',url='/academy/')
        # Demo content is shown on the public website so the public pages have examples.
        from dqtech_apps.classrooms.models import ClassroomSession
        from dqtech_apps.study.models import StudyGroup
        Course.objects.for_org(org).filter(published=True,archived=False).update(public=True)
        ClassroomSession.objects.for_org(org).filter(cancelled=False).update(public=True)
        StudyGroup.objects.for_org(org).filter(archived=False).update(public=True)
        PriceListing.objects.for_org(org).filter(archived=False).update(public=True)
        self.stdout.write(self.style.SUCCESS('Demo learning and collaboration content is ready.'))
