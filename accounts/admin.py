from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Role', {'fields': ('role',)}),
    )
    actions = ['make_resident', 'make_admin', 'activate_users', 'deactivate_users']

    def make_resident(self, request, queryset):
        queryset.update(role='resident')
    make_resident.short_description = "Make selected users Resident"

    def make_admin(self, request, queryset):
        queryset.update(role='admin')
    make_admin.short_description = "Make selected users Admin"

    def activate_users(self, request, queryset):
        queryset.update(is_active=True)
    activate_users.short_description = "Activate selected users"

    def deactivate_users(self, request, queryset):
        queryset.update(is_active=False)
    deactivate_users.short_description = "Deactivate selected users"
