from django.contrib import admin
from .models import Programme, StaffProfile, WifiContact, WifiPlan, WorkRequest


@admin.register(Programme)
class ProgrammeAdmin(admin.ModelAdmin):
    list_display = ['title', 'category', 'featured', 'published', 'order']
    list_filter = ['category', 'featured', 'published']
    list_editable = ['featured', 'published', 'order']
    prepopulated_fields = {'slug': ['title']}
    search_fields = ['title', 'tagline']


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ['name', 'role_title', 'published', 'order']
    list_editable = ['published', 'order']
    prepopulated_fields = {'slug': ['name']}
    filter_horizontal = ['programmes']
    search_fields = ['name', 'role_title', 'expertise']


@admin.register(WorkRequest)
class WorkRequestAdmin(admin.ModelAdmin):
    list_display = ['reference', 'title', 'kind', 'name', 'status', 'created_at']
    list_filter = ['status', 'kind', 'organisation']
    search_fields = ['reference', 'title', 'name', 'email', 'company']
    readonly_fields = ['reference', 'created_at', 'updated_at']


@admin.register(WifiPlan)
class WifiPlanAdmin(admin.ModelAdmin):
    list_display = ['name', 'validity_days', 'price', 'currency', 'popular', 'active', 'order']
    list_editable = ['price', 'popular', 'active', 'order']


@admin.register(WifiContact)
class WifiContactAdmin(admin.ModelAdmin):
    list_display = ['name', 'phone', 'whatsapp', 'active', 'order']
    list_editable = ['phone', 'whatsapp', 'active', 'order']
