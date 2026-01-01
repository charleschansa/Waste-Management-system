from django.db import models
from django.conf import settings
from django.utils import timezone


class Vehicle(models.Model):
    name = models.CharField(max_length=120)
    license_plate = models.CharField(max_length=40, unique=True)
    capacity_kg = models.PositiveIntegerField(null=True, blank=True)
    active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return f"{self.name} ({self.license_plate})"


class Category(models.Model):
    name = models.CharField(max_length=100)

    def __str__(self):
        return self.name


class WasteRequest(models.Model):
    STATUS_CHOICES = (
        ('pending', 'Pending'),
        ('scheduled', 'Scheduled'),
        ('en_route', 'En Route'),
        ('completed', 'Completed'),
        ('missed', 'Missed'),
        ('cancelled', 'Cancelled'),
    )
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    category = models.ForeignKey(Category, on_delete=models.SET_NULL, null=True)
    # New: explicit waste type for easy filtering/classification
    WASTE_TYPE_CHOICES = (
        ('organic', 'Organic'),
        ('recyclable', 'Recyclable'),
        ('plastic', 'Plastic'),
        ('glass', 'Glass'),
        ('paper', 'Paper'),
        ('hazardous', 'Hazardous'),
        ('other', 'Other'),
    )
    waste_type = models.CharField(max_length=30, choices=WASTE_TYPE_CHOICES, default='other')

    # quantity and unit
    quantity = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    QUANTITY_UNIT_CHOICES = (
        ('kg', 'KG'),
        ('bags', 'Bags'),
    )
    quantity_unit = models.CharField(max_length=10, choices=QUANTITY_UNIT_CHOICES, default='kg')

    location = models.CharField(max_length=255)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    details = models.TextField(blank=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    scheduled_date = models.DateField(null=True, blank=True)
    preferred_time = models.TimeField(null=True, blank=True)
    photo = models.ImageField(upload_to='waste_photos/', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    tracking_status = models.CharField(
        max_length=50,
        choices=[
            ('created', 'Created'),
            ('in_progress', 'In Progress'),
            ('completed', 'Completed')
        ],
        default='created'
    )
    driver = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_requests'
    )
    vehicle = models.ForeignKey(
        Vehicle,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='waste_requests'
    )
    en_route_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    missed_at = models.DateTimeField(null=True, blank=True)
    completion_photo = models.ImageField(upload_to='waste_completions/', null=True, blank=True)
    completion_notes = models.TextField(blank=True)

    def mark_en_route(self):
        self.status = 'en_route'
        self.tracking_status = 'in_progress'
        self.en_route_at = timezone.now()
        self.save(update_fields=['status', 'tracking_status', 'en_route_at'])

    def mark_completed(self, commit=True):
        self.status = 'completed'
        self.tracking_status = 'completed'
        self.completed_at = timezone.now()
        if commit:
            self.save(update_fields=['status', 'tracking_status', 'completed_at', 'completion_photo', 'completion_notes'])

    def mark_missed(self, reason=None):
        self.status = 'missed'
        self.tracking_status = 'in_progress'
        self.missed_at = timezone.now()
        update_fields = ['status', 'tracking_status', 'missed_at']
        if reason is not None:
            self.completion_notes = reason
            update_fields.append('completion_notes')
        self.save(update_fields=update_fields)

    def __str__(self):
        return f"Request #{self.id} by {self.user} - {self.status}"


class Notification(models.Model):
    user = models.ForeignKey('accounts.User', on_delete=models.CASCADE)
    message = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    read = models.BooleanField(default=False)

    def __str__(self):
        return f"Notification to {self.user} - {'read' if self.read else 'unread'}"


class RequestFeatureSnapshot(models.Model):
    request = models.ForeignKey(WasteRequest, related_name='feature_snapshots', on_delete=models.CASCADE)
    captured_at = models.DateTimeField(auto_now_add=True)
    status = models.CharField(max_length=20)
    waste_type = models.CharField(max_length=30)
    category_name = models.CharField(max_length=100, blank=True)
    scheduled_date = models.DateField(null=True, blank=True)
    preferred_time = models.TimeField(null=True, blank=True)
    quantity = models.DecimalField(max_digits=7, decimal_places=2, null=True, blank=True)
    quantity_unit = models.CharField(max_length=10, blank=True)
    location = models.CharField(max_length=255)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    driver_id = models.IntegerField(null=True, blank=True)
    vehicle_id = models.IntegerField(null=True, blank=True)

    class Meta:
        ordering = ['-captured_at']

    def __str__(self):
        return f"Snapshot for request #{self.request_id} at {self.captured_at:%Y-%m-%d %H:%M}"
