from django.db.models.signals import post_save
from django.dispatch import receiver
from .models import Notification


@receiver(post_save, sender=Notification, dispatch_uid='notification_email_alert')
def email_alert(sender, instance, created, **kwargs):
    from .email import send_after_commit
    from dqtech_apps.notifications.models import EmailPreference
    if not created:
        return
    user = instance.user
    pref = EmailPreference.objects.filter(user=user).first()
    if not user.email or not user.is_active or (pref and not pref.email_alerts):
        return
    send_after_commit(instance.organisation, [user.email], f'DQTECH · {instance.title}'[:150], 'notification',
                      {'notification': instance, 'user': user})
