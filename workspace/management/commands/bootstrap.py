import getpass
from datetime import timedelta
from django.core.management.base import BaseCommand, CommandError
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone
from workspace.models import Organisation, Membership, ExternalPlatform


class Command(BaseCommand):
    help = 'Create a workspace owner with an interactively entered password.'

    def add_arguments(self, parser):
        parser.add_argument('--username', required=True)
        parser.add_argument('--email', required=True)
        parser.add_argument('--organisation', default='Digital Quotient Technologies')
        parser.add_argument('--slug', default='dqtech')

    @transaction.atomic
    def handle(self, *args, **options):
        if User.objects.filter(username=options['username']).exists():
            raise CommandError('That user already exists; bootstrap never changes existing passwords or access.')
        user = User(username=options['username'], email=options['email'])
        password = getpass.getpass('Owner password: ')
        if password != getpass.getpass('Confirm password: '):
            raise CommandError('Passwords did not match.')
        try:
            validate_password(password, user)
        except ValidationError as error:
            raise CommandError('; '.join(error.messages))
        user.set_password(password)
        user.save()
        org, _ = Organisation.objects.get_or_create(slug=options['slug'], defaults={'name': options['organisation']})
        Membership.objects.create(user=user, organisation=org, role='owner')
        for kind, name, description in [
            ('shopping', 'DQTECH Shopping', 'Our separate Oscar-powered shopping platform. Discover products and continue your shopping experience on the main platform.'),
            ('legacy', 'DQTECH Legacy', 'Visit the dedicated Legacy system, developed and operated as a separate platform.')]:
            ExternalPlatform.objects.get_or_create(organisation=org, kind=kind, defaults={'name': name, 'description': description})
        self.stdout.write(self.style.SUCCESS('Workspace owner created. Configure external URLs from Connected platforms.'))
