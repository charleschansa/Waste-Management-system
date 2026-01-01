from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('waste', '0004_wasterequest_driver_wasterequest_tracking_status'),
    ]

    operations = [
        migrations.AddField(
            model_name='wasterequest',
            name='latitude',
            field=models.DecimalField(blank=True, decimal_places=6, max_digits=9, null=True),
        ),
        migrations.AddField(
            model_name='wasterequest',
            name='longitude',
            field=models.DecimalField(blank=True, decimal_places=6, max_digits=9, null=True),
        ),
    ]
