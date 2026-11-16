import hashlib
import io
import json
import os
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand,CommandError
from dqtech_apps.files.models import Attachment


class Command(BaseCommand):
    help='Create a portable logical data/private-file snapshot. Pause writes first; protect this sensitive archive.'

    def add_arguments(self,parser):
        parser.add_argument('--output',required=True)

    def handle(self,*args,**options):
        output=Path(options['output']).resolve()
        media=Path(settings.MEDIA_ROOT).resolve()
        if output==media or media in output.parents:
            raise CommandError('The snapshot must be stored outside private media.')
        if output.exists():
            raise CommandError('Choose a new snapshot filename; existing backups are never overwritten.')
        fixture=io.StringIO()
        call_command('dumpdata',use_natural_foreign_keys=True,use_natural_primary_keys=True,
            exclude=['contenttypes','auth.permission','sessions','admin.logentry'],stdout=fixture,verbosity=0)
        dataset=fixture.getvalue().encode()
        manifest={'format':1,'files':{'dataset.json':hashlib.sha256(dataset).hexdigest()}}
        output.parent.mkdir(parents=True,exist_ok=True)
        try:
            with output.open('xb') as stream:
                os.chmod(output,0o600)
                with ZipFile(stream,'w',ZIP_DEFLATED) as archive:
                    archive.writestr('dataset.json',dataset)
                    for attachment in Attachment.objects.all().iterator():
                        path=(media/attachment.file.name).resolve()
                        if media not in path.parents or not path.is_file():
                            raise CommandError('A private attachment is missing or outside private storage; snapshot aborted.')
                        name='media/'+attachment.file.name.replace('\\','/')
                        digest=hashlib.sha256()
                        with path.open('rb') as source,archive.open(name,'w') as target:
                            while chunk:=source.read(1024*1024):
                                digest.update(chunk);target.write(chunk)
                        manifest['files'][name]=digest.hexdigest()
                    archive.writestr('manifest.json',json.dumps(manifest))
        except Exception:
            if output.exists():
                output.unlink()
            raise
        self.stdout.write(self.style.SUCCESS('Snapshot created. It contains sensitive account data; store securely and keep encryption keys separately.'))
