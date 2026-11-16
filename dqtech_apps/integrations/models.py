from django.db import models
from dqtech_apps.core.models import TenantRecord


class ExternalPlatform(TenantRecord):
    kind = models.CharField(max_length=20, choices=[('shopping', 'Shopping platform'), ('legacy', 'Legacy platform')])
    name = models.CharField(max_length=120)
    description = models.TextField()
    url = models.URLField(blank=True)
    referral_parameter=models.CharField(max_length=60,blank=True)
    referral_value=models.CharField(max_length=160,blank=True)

    class Meta:
        db_table = "workspace_externalplatform"
        constraints = [models.UniqueConstraint(fields=['organisation', 'kind'], name='unique_platform_kind')]


class IntegrationSettings(TenantRecord):
    smtp_enabled = models.BooleanField(default=False)
    smtp_host = models.CharField(max_length=253, blank=True)
    smtp_port = models.PositiveIntegerField(default=587)
    smtp_security = models.CharField(max_length=12, choices=[('starttls','STARTTLS'),('ssl','TLS / SSL')], default='starttls')
    smtp_username = models.CharField(max_length=254, blank=True)
    smtp_password_ciphertext = models.TextField(blank=True, editable=False)
    smtp_from_email = models.EmailField(blank=True)
    price_source_hosts = models.TextField(blank=True)
    wifi_provider = models.CharField(max_length=120, blank=True)
    wifi_controller_url = models.URLField(blank=True)
    wifi_site_id = models.CharField(max_length=120, blank=True)
    wifi_api_key_ciphertext = models.TextField(blank=True, editable=False)
    hosting_provider = models.CharField(max_length=120, blank=True)
    public_url = models.URLField(blank=True)
    hosting_notes = models.TextField(blank=True)

    class Meta:
        db_table = "workspace_integrationsettings"
        constraints = [models.UniqueConstraint(fields=['organisation'],name='unique_org_integration_settings')]
