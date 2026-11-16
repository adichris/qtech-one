"""Email delivery for workspace alerts.

Uses the organisation's enabled dashboard SMTP settings when present, otherwise
the server's EMAIL_BACKEND. Delivery failures are logged and never break the
request that triggered them.
"""
import logging
from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.db import transaction
from django.template.loader import render_to_string

log = logging.getLogger(__name__)


def site_url(organisation=None):
    from dqtech_apps.integrations.models import IntegrationSettings
    config = IntegrationSettings.objects.filter(organisation=organisation).first() if organisation else None
    base = (config.public_url if config and config.public_url else settings.DQTECH_SITE_URL)
    return base.rstrip('/')


def send_email(organisation, to, subject, template, context):
    """Render website/email/<template>.txt|.html and send to a list of addresses."""
    if not settings.DQTECH_EMAIL_ALERTS or not to:
        return False
    from dqtech_apps.integrations.models import IntegrationSettings
    context = {'site_url': site_url(organisation), 'organisation': organisation, **context}
    subject = ' '.join(subject.split())[:180]
    text = render_to_string(f'email/{template}.txt', context)
    html = render_to_string(f'email/{template}.html', context)
    config = IntegrationSettings.objects.filter(organisation=organisation, smtp_enabled=True).first() if organisation else None
    try:
        if config:
            from dqtech_apps.integrations.settings_views import org_email_connection
            message = EmailMultiAlternatives(subject, text, config.smtp_from_email, to, connection=org_email_connection(config))
        else:
            message = EmailMultiAlternatives(subject, text, settings.DEFAULT_FROM_EMAIL, to)
        message.attach_alternative(html, 'text/html')
        message.send()
        return True
    except Exception:
        log.error('Email alert delivery failed (organisation %s).', getattr(organisation, 'pk', None))
        return False


def send_after_commit(*args, **kwargs):
    transaction.on_commit(lambda: send_email(*args, **kwargs))
