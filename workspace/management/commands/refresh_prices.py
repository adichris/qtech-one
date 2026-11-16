from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from workspace.models import PriceSource, PriceListing, PriceObservation, AuditEvent
from workspace.scraping import read_source


class Command(BaseCommand):
    help='Refresh enabled, approved JSON-LD price sources. Suitable for an hourly scheduler.'

    def add_arguments(self,parser):
        parser.add_argument('--organisation',type=int)

    def handle(self,*args,**options):
        sources=PriceSource.objects.filter(enabled=True)
        if options.get('organisation'):
            sources=sources.filter(organisation_id=options['organisation'])
        for source_id in sources.values_list('pk',flat=True):
            try:
                with transaction.atomic():
                    source=PriceSource.objects.select_for_update().get(pk=source_id)
                    if not source.enabled:
                        continue
                    rows=read_source(source)
                    now=timezone.now()
                    for row in rows:
                        listing,_=PriceListing.objects.update_or_create(organisation=source.organisation,source_url=source.url,
                            product=row['product'],vendor=row['vendor'],defaults={**row,'observed_at':now,'is_sample':False,'archived':False})
                        PriceObservation.objects.create(organisation=source.organisation,listing=listing,price=listing.price,observed_at=now)
                    source.last_run,source.last_error=now,''
                    source.save(update_fields=['last_run','last_error','updated_at'])
                    AuditEvent.objects.create(organisation=source.organisation,action='Refreshed price source',object_ref=str(source.pk))
                self.stdout.write(f'Refreshed source {source_id}: {len(rows)} offers.')
            except Exception as error:
                PriceSource.objects.filter(pk=source_id).update(last_run=timezone.now(),last_error=str(error)[:500])
                self.stderr.write(f'Source {source_id} failed: {type(error).__name__}')
