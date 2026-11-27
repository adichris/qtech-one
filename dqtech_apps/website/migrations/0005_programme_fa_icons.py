from django.db import migrations, models

SYMBOLS = {'◈': 'fa-globe', '▦': 'fa-mobile-screen-button', '✦': 'fa-palette', '✈': 'fa-map-location-dot', '◬': 'fa-helicopter', '⌕': 'fa-flask', '▥': 'fa-building-columns', '◇': 'fa-graduation-cap', '▷': 'fa-video', '◎': 'fa-users'}


def forwards(apps, schema_editor):
    Programme = apps.get_model('website', 'Programme')
    for p in Programme.objects.all():
        new = SYMBOLS.get(p.icon) or (p.icon if p.icon.startswith('fa-') else 'fa-graduation-cap')
        if new != p.icon:
            p.icon = new
            p.save(update_fields=['icon'])


class Migration(migrations.Migration):
    dependencies = [('website', '0004_seed_wifi')]
    operations = [
        migrations.AlterField('programme', 'icon', models.CharField(default='fa-graduation-cap', help_text='Font Awesome 6 Free solid icon class, e.g. fa-globe.', max_length=40)),
        migrations.RunPython(forwards, migrations.RunPython.noop),
    ]
