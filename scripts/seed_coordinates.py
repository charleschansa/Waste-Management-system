from django.contrib.auth import get_user_model
from waste.models import Category, WasteRequest

User = get_user_model()
user = User.objects.order_by('id').first()
if not user:
    print('No users found; skipping sample request seeding.')
else:
    cat, _ = Category.objects.get_or_create(name='Organic')
    samples = [
        (6.5244, 3.3792, 'Ikeja, Lagos'),
        (6.4654, 3.4064, 'Victoria Island, Lagos'),
        (6.6000, 3.3500, 'Agege, Lagos'),
    ]
    for index, (lat, lng, location) in enumerate(samples, start=1):
        req, created = WasteRequest.objects.get_or_create(
            user=user,
            location=location,
            defaults={
                'category': cat,
                'waste_type': 'organic',
                'status': 'pending',
            },
        )
        req.latitude = lat
        req.longitude = lng
        if req.category is None:
            req.category = cat
        req.save()
        action = 'Created' if created else 'Updated'
        print(f"{action} request #{req.id} at {location}")
