from __future__ import annotations

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import RequestFeatureSnapshot, WasteRequest


@receiver(post_save, sender=WasteRequest)
def capture_waste_request_snapshot(sender, instance: WasteRequest, created: bool, **kwargs):
    """Persist a feature snapshot whenever a waste request changes.

    Capturing the historical distribution of request metadata now lets us train
    predictive dispatch models later without retrofitting the data pipeline."""
    category_name = instance.category.name if instance.category else ''
    RequestFeatureSnapshot.objects.create(
        request=instance,
        status=instance.status,
        waste_type=instance.waste_type,
        category_name=category_name,
        scheduled_date=instance.scheduled_date,
        preferred_time=instance.preferred_time,
        quantity=instance.quantity,
        quantity_unit=instance.quantity_unit,
        location=instance.location,
        latitude=instance.latitude,
        longitude=instance.longitude,
        driver_id=instance.driver_id,
        vehicle_id=instance.vehicle_id,
    )

    # Optional: ensure assigned drivers get grouped automatically
    if instance.driver_id:
        User = get_user_model()
        try:
            driver = User.objects.get(pk=instance.driver_id)
        except User.DoesNotExist:
            return

        drivers_group, _ = Group.objects.get_or_create(name='Drivers')
        if not driver.groups.filter(pk=drivers_group.pk).exists():
            driver.groups.add(drivers_group)
