from django.contrib import admin
from dqtech_apps.core.admin import PlatformAdmin, AuditAdmin
from .models import PriceListing, PriceObservation, PriceSource

admin.site.register(PriceListing,PlatformAdmin)
admin.site.register(PriceObservation,PlatformAdmin)
admin.site.register(PriceSource,PlatformAdmin)
