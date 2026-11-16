import secrets
from datetime import timedelta
from pathlib import Path
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from django.db import transaction
from django.utils import timezone
from workspace.models import (Organisation, Membership, ServiceRequest, Course, Enrollment, StudyGroup,
    ClassroomSession, Booking, PriceListing, ExternalPlatform, AuditEvent)


class Command(BaseCommand):
    help = 'Seed an isolated, explicitly labelled demo workspace. Never use with customer data.'

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError('Demo data is only permitted with DJANGO_DEBUG=1.')
        if User.objects.filter(username='demo').exists():
            self.stdout.write('Demo already exists. Credentials are in runtime/demo-access.txt.')
            return
        org = Organisation.objects.create(name='DQTECH · Demo workspace', slug='dqtech-demo')
        password = secrets.token_urlsafe(18)
        user = User.objects.create_user('demo', 'demo@example.invalid', password, first_name='Alex', last_name='Mensah')
        Membership.objects.create(user=user, organisation=org, role='owner')
        now = timezone.now()
        for title, service, status in [('UENR campus aerial survey', 'drone', 'active'), ('Research data analysis support', 'research', 'review'), ('Digital workspace onboarding', 'institution', 'new')]:
            obj = ServiceRequest.objects.create(organisation=org, title=title, service=service, status=status,
                description='Demonstration request. Scope, timelines, and deliverables will be agreed with the service team.',
                location='Sunyani, Ghana', created_by=user, requested_date=(now + timedelta(days=14)).date())
            AuditEvent.objects.create(organisation=org, actor=user, action='Submitted service request', object_ref=str(obj.pk))
        for title, category, summary, instructor, duration in [
            ('AI for everyday productivity', 'AI Academy', 'Build useful AI workflows for research, communication, and your daily work.', 'DQTECH Academy team', '4 weeks'),
            ('Data analytics with Python', 'Digital Skills', 'Turn raw data into clear insights with hands-on Python projects.', 'Digital Skills team', '6 weeks'),
            ('Confident on camera', 'Telegenic Training', 'Develop your voice, presence, and presentation skills for the screen.', 'Media Training team', '3 weeks')]:
            course = Course.objects.create(organisation=org, title=title, category=category, summary=summary, instructor=instructor, duration=duration, start_date=(now + timedelta(days=7)).date())
            if category == 'AI Academy':
                Enrollment.objects.create(organisation=org, course=course, user=user)
        for title, topic in [('AI builders circle', 'Artificial intelligence'), ('Research together', 'Research & methodology'), ('Python practice lab', 'Programming')]:
            group = StudyGroup.objects.create(organisation=org, title=title, topic=topic, description='A welcoming group for sharing ideas, tackling challenges, and learning through practice.', meeting_note='Meeting schedule coordinated by the group facilitator.')
            if topic == 'Artificial intelligence':
                group.members.add(user)
        for i, title in enumerate(['AI open lab', 'Research writing workshop', 'Digital skills study session']):
            start = (now + timedelta(days=i+1)).replace(hour=14, minute=0, second=0, microsecond=0)
            session = ClassroomSession.objects.create(organisation=org, title=title, starts_at=start, ends_at=start+timedelta(hours=2), host='DQTECH team')
            if i == 0:
                Booking.objects.create(organisation=org, session=session, user=user)
        for product, category, vendor, price in [('Learning laptop · 16GB / 512GB', 'Laptops', 'Sample vendor A', '6500.00'), ('Learning laptop · 16GB / 512GB', 'Laptops', 'Sample vendor B', '6250.00'), ('Wireless presentation kit', 'Accessories', 'Sample vendor C', '480.00')]:
            PriceListing.objects.create(organisation=org, product=product, category=category, vendor=vendor, price=price, observed_at=now, is_sample=True)
        for kind, name, description in [('shopping', 'DQTECH Shopping', 'Continue to our separate Oscar-powered shopping platform. The connection will be configured when its URL is available.'), ('legacy', 'DQTECH Legacy', 'The Legacy system is developed separately. Access its main website here once connected.')]:
            ExternalPlatform.objects.create(organisation=org, kind=kind, name=name, description=description)
        runtime = settings.BASE_DIR / 'runtime'
        runtime.mkdir(exist_ok=True)
        (runtime / 'demo-access.txt').write_text(f'Local demo only\nUsername: demo\nPassword: {password}\n', encoding='utf-8')
        self.stdout.write(self.style.SUCCESS('Demo created. Local credentials saved to runtime/demo-access.txt (excluded from source archives).'))
