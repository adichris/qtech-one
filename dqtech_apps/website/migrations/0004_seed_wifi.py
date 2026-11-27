from decimal import Decimal
from django.db import migrations

# From the Digital Quotient Starlink-Powered WiFi flyer (UENR Hall 2 and environs, Sunyani).
PLANS = [('1 GB', '1', 1, '3', 10, False), ('3 GB', '3', 3, '7', 20, False), ('5 GB', '5', 4, '10', 30, False),
         ('10 GB', '10', 6, '16', 40, False), ('20 GB', '20', 7, '25', 50, False)]
CONTACTS = [('Chris', '0599 784 780', 10), ('Arnold', '0247 024 401', 20)]


def seed(apps, schema_editor):
    WifiPlan = apps.get_model('website', 'WifiPlan')
    WifiContact = apps.get_model('website', 'WifiContact')
    for name, gb, days, price, order, popular in PLANS:
        WifiPlan.objects.get_or_create(name=name, validity_days=days, defaults=dict(
            data_gb=Decimal(gb), price=Decimal(price), currency='GHS', order=order, popular=popular))
    for name, phone, order in CONTACTS:
        WifiContact.objects.get_or_create(name=name, phone=phone, defaults={'order': order, 'whatsapp': True})


def unseed(apps, schema_editor):
    apps.get_model('website', 'WifiPlan').objects.filter(name__in=[p[0] for p in PLANS]).delete()
    apps.get_model('website', 'WifiContact').objects.filter(name__in=[c[0] for c in CONTACTS]).delete()


class Migration(migrations.Migration):
    dependencies = [('website', '0003_wifi_and_work_types')]
    operations = [migrations.RunPython(seed, unseed)]
