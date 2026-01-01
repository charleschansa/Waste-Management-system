from django.contrib import admin
from django.utils.html import format_html

from .models import Category, WasteRequest, Vehicle, RequestFeatureSnapshot


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('id', 'name')


@admin.register(Vehicle)
class VehicleAdmin(admin.ModelAdmin):
    list_display = ('name', 'license_plate', 'capacity_kg', 'active')
    list_filter = ('active',)
    search_fields = ('name', 'license_plate')


@admin.register(WasteRequest)
class WasteRequestAdmin(admin.ModelAdmin):
    list_display = (
        'id',
        'user',
        'driver',
        'vehicle',
        'waste_type',
        'status',
        'scheduled_date',
        'short_details',
        'has_photo',
        'has_completion_photo',
        'created_at',
    )
    list_filter = ('status', 'category', 'waste_type', 'scheduled_date', 'created_at', 'vehicle')
    search_fields = ('user__email', 'user__username', 'location', 'details')
    readonly_fields = ('photo_preview', 'completion_photo_preview', 'created_at', 'en_route_at', 'completed_at', 'missed_at')
    fieldsets = (
        ('Requester', {'fields': ('user', 'driver', 'vehicle')}),
        (
            'Waste Information',
            {
                'fields': (
                    'category',
                    'waste_type',
                    'quantity',
                    'quantity_unit',
                    'details',
                )
            },
        ),
        (
            'Schedule & Status',
            {
                'fields': (
                    'status',
                    'tracking_status',
                    'scheduled_date',
                    'preferred_time',
                    'en_route_at',
                    'completed_at',
                    'missed_at',
                )
            },
        ),
        (
            'Location',
            {
                'fields': (
                    'location',
                    'latitude',
                    'longitude',
                )
            },
        ),
        (
            'Attachments',
            {
                'fields': (
                    'photo',
                    'photo_preview',
                    'completion_photo',
                    'completion_photo_preview',
                    'completion_notes',
                )
            },
        ),
        (
            'Metadata',
            {
                'classes': ('collapse',),
                'fields': ('created_at',),
            },
        ),
    )

    @admin.display(description='Details')
    def short_details(self, obj):
        if not obj.details:
            return '-'
        if len(obj.details) > 60:
            return f"{obj.details[:60]}..."
        return obj.details

    @admin.display(boolean=True, description='Photo')
    def has_photo(self, obj):
        return bool(obj.photo)

    @admin.display(description='Photo preview')
    def photo_preview(self, obj):
        if obj.photo:
            return format_html(
                '<img src="{}" alt="Uploaded photo for request {}" style="max-width: 360px; border-radius: 12px; box-shadow: 0 12px 32px -24px rgba(15,23,42,0.6);" />',
                obj.photo.url,
                obj.id,
            )
        return 'No photo uploaded'

    @admin.display(boolean=True, description='Completion photo')
    def has_completion_photo(self, obj):
        return bool(obj.completion_photo)

    @admin.display(description='Completion preview')
    def completion_photo_preview(self, obj):
        if obj.completion_photo:
            return format_html(
                '<img src="{}" alt="Completion photo for request {}" style="max-width: 360px; border-radius: 12px; box-shadow: 0 12px 32px -24px rgba(15,23,42,0.6);" />',
                obj.completion_photo.url,
                obj.id,
            )
        return 'No completion photo uploaded'


@admin.register(RequestFeatureSnapshot)
class RequestFeatureSnapshotAdmin(admin.ModelAdmin):
    list_display = (
        'request',
        'status',
        'category_name',
        'scheduled_date',
        'quantity',
        'captured_at',
    )
    list_filter = ('status', 'category_name', 'scheduled_date', 'captured_at')
    search_fields = ('request__id', 'location', 'category_name')
    readonly_fields = tuple(field.name for field in RequestFeatureSnapshot._meta.fields)
