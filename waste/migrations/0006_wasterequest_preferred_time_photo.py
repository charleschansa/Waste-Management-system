from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('waste', '0005_wasterequest_latitude_longitude'),
    ]

    operations = [
        migrations.AddField(
            model_name='wasterequest',
            name='preferred_time',
            field=models.TimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='wasterequest',
            name='photo',
            field=models.ImageField(blank=True, null=True, upload_to='waste_photos/'),
        ),
    ]
