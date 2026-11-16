import time
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import close_old_connections


class Command(BaseCommand):
    help='Run hourly price refreshes in a dedicated worker process.'

    def handle(self,*args,**options):
        try:
            while True:
                close_old_connections()
                call_command('refresh_prices')
                time.sleep(3600)
        except KeyboardInterrupt:
            self.stdout.write('Price worker stopped.')
