import hashlib
import io
import json
import tempfile
from pathlib import Path,PurePosixPath
from zipfile import ZipFile
from django.conf import settings
from django.core.management import call_command
from django.core.management.base import BaseCommand,CommandError
from django.db import connections
from django.contrib.auth import get_user_model
from dqtech_apps.organisations.models import Organisation


class Command(BaseCommand):
    help='Restore a logical snapshot only to an empty isolated restore_check database and a separate empty media directory.'

    def add_arguments(self,parser):
        parser.add_argument('--input',required=True)
        parser.add_argument('--media-root',required=True)
        parser.add_argument('--confirm-empty',action='store_true')

    def handle(self,*args,**options):
        if not options['confirm_empty'] or 'restore_check' not in connections:
            raise CommandError('Configure DQTECH_RESTORE_DATABASE_URL and pass --confirm-empty for an isolated restore.')
        target=connections['restore_check'].settings_dict
        default=connections['default'].settings_dict
        identity=lambda value:tuple(str(value.get(key,'')) for key in ('ENGINE','HOST','PORT','NAME'))
        if identity(target)==identity(default):
            raise CommandError('The restore database must be different from the live database.')
        media=Path(options['media_root']).resolve()
        live=Path(settings.MEDIA_ROOT).resolve()
        if media==live or live in media.parents or media in live.parents:
            raise CommandError('Use a separate private media directory outside live storage.')
        if media.exists() and any(media.iterdir()):
            raise CommandError('The restore media directory must be empty.')
        if Organisation.objects.using('restore_check').exists() or get_user_model().objects.using('restore_check').exists():
            raise CommandError('The restore database already contains business records or users.')
        with ZipFile(options['input']) as archive:
            names=archive.namelist()
            if len(names)!=len(set(names)) or len(names)>100000:
                raise CommandError('Invalid snapshot entry list.')
            for name in names:
                path=PurePosixPath(name)
                if path.is_absolute() or '..' in path.parts or '\\' in name or (name not in ('dataset.json','manifest.json') and not name.startswith('media/')):
                    raise CommandError('Invalid snapshot path.')
            if sum(info.file_size for info in archive.infolist())>5*1024**3:
                raise CommandError('Snapshot exceeds the 5 GB logical restore limit; use native PostgreSQL restore.')
            manifest=json.loads(archive.read('manifest.json'))
            if manifest.get('format')!=1 or set(manifest.get('files',{}))!=set(names)-{'manifest.json'}:
                raise CommandError('Snapshot manifest does not match its contents.')
            for name,expected in manifest['files'].items():
                digest=hashlib.sha256()
                with archive.open(name) as stream:
                    while chunk:=stream.read(1024*1024):
                        digest.update(chunk)
                if digest.hexdigest()!=expected:
                    raise CommandError('Snapshot checksum verification failed.')
            with tempfile.TemporaryDirectory(prefix='dqtech-restore-') as scratch:
                fixture=Path(scratch)/'dataset.json'
                fixture.write_bytes(archive.read('dataset.json'))
                call_command('loaddata',str(fixture),database='restore_check',verbosity=0)
            media.mkdir(parents=True,exist_ok=True)
            for name in names:
                if name.startswith('media/'):
                    destination=media.joinpath(*PurePosixPath(name).parts[1:]).resolve()
                    if media not in destination.parents:
                        raise CommandError('Invalid private file destination.')
                    destination.parent.mkdir(parents=True,exist_ok=True)
                    with archive.open(name) as source,destination.open('xb') as target:
                        while chunk:=source.read(1024*1024):
                            target.write(chunk)
        self.stdout.write(self.style.SUCCESS('Isolated snapshot restore completed. Verify business records, sign-in and private downloads before recovery use.'))
