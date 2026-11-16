from django.core.management.base import BaseCommand
from django.contrib.sessions.models import Session
from django.utils import timezone
from workspace.models import LoginWindow


class Command(BaseCommand):
    help='Delete expired login-rate windows and sessions. Run daily.'

    def handle(self,*args,**options):
        now=timezone.now()
        count,_=LoginWindow.objects.filter(expires_at__lt=now).delete()
        Session.objects.filter(expire_date__lt=now).delete()
        self.stdout.write(f'Removed {count} expired login windows and expired sessions.')
