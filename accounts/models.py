from django.db import models
from django.contrib.auth.models import AbstractUser


class User(AbstractUser):
    ROLE_CHOICES = (
        ('resident', 'Resident'),
        ('admin', 'Admin'),
    )
    THEME_CHOICES = (
        ('system', 'Match System'),
        ('light', 'Light'),
        ('dark', 'Dark'),
    )

    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='resident')
    profile_picture = models.ImageField(upload_to='profile_photos/', null=True, blank=True)
    phone_number = models.CharField(max_length=25, blank=True)
    job_title = models.CharField(max_length=120, blank=True)
    bio = models.TextField(blank=True)
    notify_email = models.BooleanField(default=True)
    notify_sms = models.BooleanField(default=False)
    dashboard_theme = models.CharField(max_length=20, choices=THEME_CHOICES, default='system')

    def is_resident(self):
        return self.role == 'resident'

    def is_admin(self):
        return self.role == 'admin'

    def is_driver(self):
        return self.groups.filter(name='Drivers').exists()
