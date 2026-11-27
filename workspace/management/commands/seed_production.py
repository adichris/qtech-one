import importlib
from datetime import date, timedelta
from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone
from dqtech_apps.academy.models import Course, Lesson, Question
from dqtech_apps.audit.models import AuditEvent
from dqtech_apps.integrations.models import ExternalPlatform
from dqtech_apps.organisations.models import Membership, Organisation
from dqtech_apps.study.models import StudyGroup
from dqtech_apps.website.models import Programme, StaffProfile, WifiContact, WifiPlan
from workspace.management.production_content import COURSES, STUDY_GROUPS


class DryRun(Exception):
    pass


def next_monday(days_ahead=14):
    day = timezone.localdate() + timedelta(days=days_ahead)
    return day + timedelta(days=(7 - day.weekday()) % 7)


class Command(BaseCommand):
    help = ('Seed a real (non-demo) DQTECH workspace with starter content: organisation, Academy courses with lessons and '
            'quizzes, study groups, website programmes, staff profile and WiFi plans. Safe to run repeatedly: existing '
            'records are never changed. Never creates user accounts or passwords.')

    def add_arguments(self, parser):
        parser.add_argument('--name', default='Digital Quotient Technologies', help='Organisation name if it has to be created.')
        parser.add_argument('--slug', default='', help='Organisation slug (default: DQTECH_SITE_ORGANISATION or "dqtech").')
        parser.add_argument('--owner', default='', help='Existing username to make (or restore as) the organisation owner.')
        parser.add_argument('--public', action='store_true', help='Show seeded courses and study groups on the public website.')
        parser.add_argument('--start-date', default='', help='First course start date, YYYY-MM-DD (default: a Monday ~2 weeks ahead). Later courses start a week apart.')
        parser.add_argument('--skip-academy', action='store_true')
        parser.add_argument('--skip-community', action='store_true')
        parser.add_argument('--skip-website', action='store_true', help='Skip programmes, staff profile and WiFi data.')
        parser.add_argument('--dry-run', action='store_true', help='Show what would be created without saving anything.')

    def handle(self, *args, **o):
        self.created, self.kept = [], []
        try:
            start = date.fromisoformat(o['start_date']) if o['start_date'] else next_monday()
        except ValueError:
            raise CommandError('--start-date must be YYYY-MM-DD.')
        owner = None
        if o['owner']:
            owner = User.objects.filter(username=o['owner']).first()
            if not owner:
                raise CommandError(f'No user "{o["owner"]}". Create it first (createsuperuser or bootstrap); this command never creates accounts.')
        slug = o['slug'] or getattr(settings, 'DQTECH_SITE_ORGANISATION', '') or 'dqtech'
        try:
            with transaction.atomic():
                org = self.organisation(slug, o['name'], owner)
                if not o['skip_academy']:
                    self.academy(org, start, o['public'], owner)
                if not o['skip_community']:
                    self.community(org, o['public'])
                if not o['skip_website']:
                    self.website()
                if o['dry_run']:
                    raise DryRun
        except DryRun:
            self.stdout.write(self.style.WARNING('Dry run: nothing was saved.'))
        self.report(o, slug, start)

    # -- helpers ---------------------------------------------------------------------------
    def note(self, created, label):
        (self.created if created else self.kept).append(label)

    def organisation(self, slug, name, owner):
        org, created = Organisation.objects.get_or_create(slug=slug, defaults={'name': name})
        self.note(created, f'Organisation "{org.name}" ({org.slug})')
        for kind, pname, description in [
                ('shopping', 'DQTECH Shopping', 'Our separate shopping platform. Discover products and continue on the main platform.'),
                ('legacy', 'DQTECH Legacy', 'Visit the dedicated Legacy system, developed and operated as a separate platform.')]:
            _, made = ExternalPlatform.objects.get_or_create(organisation=org, kind=kind, defaults={'name': pname, 'description': description})
            self.note(made, f'Connected platform: {pname} (set its URL under Connected platforms)')
        if owner:
            m, made = Membership.objects.get_or_create(user=owner, organisation=org, defaults={'role': 'owner'})
            changed = not made and (m.role != 'owner' or not m.active)
            if changed:
                m.role, m.active = 'owner', True
                m.save(update_fields=['role', 'active'])
            if made or changed:
                AuditEvent.objects.create(organisation=org, actor=owner, action='Owner access granted by seed_production', object_ref=str(m.pk))
            self.note(made or changed, f'Owner membership for {owner.username}')
        return org

    def academy(self, org, start, public, owner):
        for i, (title, category, duration, capacity, summary, lessons, questions) in enumerate(COURSES):
            course, made = Course.objects.for_org(org).get_or_create(organisation=org, title=title, defaults=dict(
                category=category, duration=duration, capacity=capacity, summary=summary, instructor='DQTECH Academy',
                start_date=start + timedelta(weeks=i), published=True, public=public))
            self.note(made, f'Course: {title}' + (f' (starts {course.start_date:%d %b %Y})' if made else ''))
            if not made:
                continue  # never add to or alter a course someone may already be teaching
            for pos, (ltitle, body) in enumerate(lessons, start=1):
                Lesson.objects.create(organisation=org, course=course, position=pos, title=ltitle, body=body, published=True)
            for prompt, a, b, c, correct in questions:
                Question.objects.create(organisation=org, course=course, prompt=prompt, option_a=a, option_b=b, option_c=c, correct_answer=correct)
            if owner:
                AuditEvent.objects.create(organisation=org, actor=owner, action='Created course (seed_production)', object_ref=str(course.pk))

    def community(self, org, public):
        for title, topic, description, note in STUDY_GROUPS:
            _, made = StudyGroup.objects.for_org(org).get_or_create(organisation=org, title=title, defaults=dict(
                topic=topic, description=description, meeting_note=note, public=public))
            self.note(made, f'Study group: {title}')

    def website(self):
        """Re-create seeded website content only where it is missing (e.g. a fresh database restored without it)."""
        content = importlib.import_module('dqtech_apps.website.migrations.0002_seed_content')
        wifi = importlib.import_module('dqtech_apps.website.migrations.0004_seed_wifi')
        for data in content.PROGRAMMES:
            _, made = Programme.objects.get_or_create(slug=data['slug'], defaults=data)
            self.note(made, f'Programme: {data["title"]}')
        made = not StaffProfile.objects.filter(slug='addai-christopher').exists()
        if made:
            from django.apps import apps as live_apps
            content.seed(live_apps, None)
        self.note(made, 'Staff profile: Addai Christopher')
        for name, gb, days, price, order, popular in wifi.PLANS:
            _, made = WifiPlan.objects.get_or_create(name=name, validity_days=days, defaults=dict(
                data_gb=gb, price=price, currency='GHS', order=order, popular=popular))
            self.note(made, f'WiFi plan: {name} / {days} day{"s" if days != 1 else ""} / GH₵{price}')
        for name, phone, order in wifi.CONTACTS:
            _, made = WifiContact.objects.get_or_create(name=name, phone=phone, defaults={'order': order})
            self.note(made, f'WiFi help contact: {name}')

    def report(self, o, slug, start):
        verb = 'Would create' if o['dry_run'] else 'Created'
        self.stdout.write(self.style.SUCCESS(f'{verb} {len(self.created)} item(s):'))
        for line in self.created:
            self.stdout.write(f'  + {line}')
        if self.kept:
            self.stdout.write(f'Already present, left unchanged: {len(self.kept)} item(s).')
        if o['dry_run']:
            return
        tips = []
        if not o['owner'] and not Membership.objects.filter(organisation__slug=slug, role='owner', active=True).exists():
            tips.append(f'No active owner yet: run again with --owner <username>, or sign in as a superuser and use /setup/workspace/.')
        if not o['skip_academy'] and any(c.startswith('Course:') for c in self.created):
            tips.append(f'Course start dates begin {start:%d %b %Y}, a week apart — review them under Academy before announcing.')
        if not o['public']:
            tips.append('Courses and groups are NOT on the public website. Tick "Show on public website" on each, or re-run new items with --public.')
        tips.append('Classroom sessions and price listings are not seeded: add real dates and real vendor prices yourself.')
        for tip in tips:
            self.stdout.write(self.style.WARNING(f'• {tip}'))
