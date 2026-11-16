from django.db import models
from django.core.validators import MinValueValidator
from dqtech_apps.core.models import TenantRecord


class PriceListing(TenantRecord):
    product = models.CharField(max_length=180)
    category = models.CharField(max_length=80)
    vendor = models.CharField(max_length=120)
    price = models.DecimalField(max_digits=12, decimal_places=2, validators=[MinValueValidator(0)])
    currency = models.CharField(max_length=3, default='GHS')
    source_url = models.URLField(blank=True)
    observed_at = models.DateTimeField()
    is_sample = models.BooleanField(default=False)
    archived = models.BooleanField(default=False)
    public = models.BooleanField('Show on public website', default=False, db_default=False, help_text='Lists this item on the public DQTECH website.')

    class Meta:
        db_table = "workspace_pricelisting"
        ordering = ['product', 'price']


class PriceObservation(TenantRecord):
    listing = models.ForeignKey('directory.PriceListing', on_delete=models.CASCADE, related_name='observations')
    price = models.DecimalField(max_digits=12, decimal_places=2)
    observed_at = models.DateTimeField()

    class Meta:
        db_table = "workspace_priceobservation"
        ordering = ['-observed_at']


class PriceSource(TenantRecord):
    name = models.CharField(max_length=120)
    url = models.URLField()
    enabled = models.BooleanField(default=False)
    last_run = models.DateTimeField(null=True, blank=True)
    last_error = models.CharField(max_length=500, blank=True)

    class Meta:
        db_table = "workspace_pricesource"
        constraints = [models.UniqueConstraint(fields=['organisation','url'],name='unique_price_source_url')]
