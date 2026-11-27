from io import StringIO
from django.contrib.auth.models import User
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase, override_settings
from dqtech_apps.academy.models import Course, Lesson, Question
from dqtech_apps.organisations.models import Membership, Organisation
from dqtech_apps.study.models import StudyGroup
from dqtech_apps.website.models import Programme, WifiPlan
from workspace.management.production_content import COURSES, STUDY_GROUPS


def run(*args):
    out = StringIO()
    call_command('seed_production', *args, stdout=out)
    return out.getvalue()


@override_settings(DQTECH_SITE_ORGANISATION='', DEBUG=False)
class SeedProductionTests(TestCase):
    def test_dry_run_saves_nothing(self):
        out = run('--dry-run')
        self.assertIn('Dry run', out)
        self.assertFalse(Organisation.objects.exists())

    def test_seeds_everything_idempotently_and_never_overwrites(self):
        admin = User.objects.create_superuser('admin', 'a@example.com', 'test-only-password-812')
        out = run('--owner', 'admin', '--public', '--start-date', '2027-01-11')
        org = Organisation.objects.get(slug='dqtech')
        self.assertEqual(Membership.objects.get(user=admin, organisation=org).role, 'owner')
        self.assertEqual(Course.objects.for_org(org).filter(public=True).count(), len(COURSES))
        self.assertEqual(Lesson.objects.for_org(org).count(), sum(len(c[5]) for c in COURSES))
        self.assertEqual(Question.objects.for_org(org).count(), sum(len(c[6]) for c in COURSES))
        self.assertEqual(StudyGroup.objects.for_org(org).count(), len(STUDY_GROUPS))
        self.assertEqual(str(Course.objects.for_org(org).order_by('start_date').first().start_date), '2027-01-11')
        self.assertIn('Course: Data analysis with Python', out)
        # Edits survive a re-run, and nothing is duplicated.
        Course.objects.filter(title='Digital literacy essentials').update(summary='Edited by staff')
        WifiPlan.objects.filter(name='1 GB').update(price='4')
        again = run('--owner', 'admin')
        self.assertIn('Created 0 item(s)', again)
        self.assertEqual(Course.objects.get(title='Digital literacy essentials').summary, 'Edited by staff')
        self.assertEqual(str(WifiPlan.objects.get(name='1 GB').price), '4.00')
        self.assertEqual(Course.objects.count(), len(COURSES))
        self.assertTrue(Programme.objects.filter(slug='website-design-development').exists())

    def test_private_by_default_and_unknown_owner_rejected(self):
        run()
        self.assertFalse(Course.objects.filter(public=True).exists())
        with self.assertRaises(CommandError):
            run('--owner', 'nobody')

    def test_restores_deleted_website_content(self):
        Programme.objects.all().delete()
        WifiPlan.objects.all().delete()
        run('--skip-academy', '--skip-community')
        self.assertEqual(Programme.objects.count(), 10)
        self.assertEqual(WifiPlan.objects.count(), 5)
