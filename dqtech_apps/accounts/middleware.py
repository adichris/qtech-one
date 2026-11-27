import hashlib
from datetime import timedelta
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from dqtech_apps.accounts.models import LoginWindow


class AuthenticationRateLimit:
    """Database-backed per-address limit shared by all web workers.

    Uses the direct peer address; never trusts client-supplied forwarded headers.
    Reverse proxies should additionally apply their own client-address limits.
    """
    def __init__(self, get_response):
        self.get_response=get_response

    def __call__(self, request):
        if request.method=='POST' and (request.path.startswith('/accounts/') or request.path.startswith('/join/') or request.path in ('/admin/login/','/settings/connections/','/request-work/','/wifi/','/wifi/account/','/setup/workspace/')):
            now=timezone.now()
            bucket=int(now.timestamp())//600
            key=hashlib.sha256(f'{request.META.get("REMOTE_ADDR", "unknown")}|{bucket}'.encode()).hexdigest()
            with transaction.atomic():
                row,_=LoginWindow.objects.select_for_update().get_or_create(key=key,defaults={'expires_at':now+timedelta(minutes=20)})
                if row.count>=20:
                    response=HttpResponse('Too many account requests. Try again in ten minutes.',status=429)
                    response['Retry-After']='600'
                    return response
                row.count+=1
                row.save(update_fields=['count'])
        return self.get_response(request)
