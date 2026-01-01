from django import forms
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError

from .models import Vehicle, WasteRequest


User = get_user_model()


class ScheduleForm(forms.Form):
    scheduled_date = forms.DateField(required=False, widget=forms.DateInput(attrs={'type':'date'}))
    status = forms.ChoiceField(choices=WasteRequest.STATUS_CHOICES)

    def clean_scheduled_date(self):
        d = self.cleaned_data.get('scheduled_date')
        # additional validation could go here
        return d


class WasteRequestForm(forms.ModelForm):
    scheduled_date = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    preferred_time = forms.TimeField(required=False, widget=forms.TimeInput(attrs={'type': 'time'}))
    photo = forms.ImageField(required=False)
    latitude = forms.DecimalField(
        required=False,
        min_value=-90,
        max_value=90,
        widget=forms.HiddenInput(),
    )
    longitude = forms.DecimalField(
        required=False,
        min_value=-180,
        max_value=180,
        widget=forms.HiddenInput(),
    )

    class Meta:
        model = WasteRequest
        fields = (
            'waste_type',
            'category',
            'quantity',
            'quantity_unit',
            'location',
            'latitude',
            'longitude',
            'details',
            'scheduled_date',
            'preferred_time',
            'photo',
        )
        widgets = {
            'category': forms.Select(attrs={'class': 'form-select'}),
            'waste_type': forms.Select(attrs={'class': 'form-select'}),
            'quantity': forms.NumberInput(attrs={'class': 'form-control', 'step': 'any'}),
            'quantity_unit': forms.Select(attrs={'class': 'form-select'}),
            'location': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Plot 5, Lundazi Avenue'}),
            'details': forms.Textarea(attrs={'class': 'form-control', 'rows': 3, 'placeholder': 'Include any helpful notes for the crew'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['scheduled_date'].widget.attrs.update({'class': 'form-control'})
        self.fields['preferred_time'].widget.attrs.update({'class': 'form-control'})
        self.fields['photo'].widget.attrs.update({'class': 'form-control', 'accept': 'image/*'})
        self.fields['latitude'].widget.attrs.update({'id': 'id_latitude'})
        self.fields['longitude'].widget.attrs.update({'id': 'id_longitude'})

    def clean_location(self):
        loc = self.cleaned_data.get('location', '')
        if not loc or len(loc.strip()) < 3:
            raise forms.ValidationError('Please provide a more specific location (min 3 chars).')
        return loc.strip()

    def clean_quantity(self):
        q = self.cleaned_data.get('quantity')
        if q is None:
            return q
        try:
            if q <= 0:
                raise forms.ValidationError('Quantity must be greater than zero.')
        except TypeError:
            raise forms.ValidationError('Invalid quantity value.')
        return q


class ReportForm(forms.Form):
    start_date = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    end_date = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    status = forms.ChoiceField(required=False, choices=[('', 'All')] + list(WasteRequest.STATUS_CHOICES))


class DriverAssignmentForm(forms.Form):
    driver = forms.ModelChoiceField(label='Driver', queryset=User.objects.none())
    vehicle = forms.ModelChoiceField(label='Vehicle', queryset=Vehicle.objects.filter(active=True), required=False)
    scheduled_date = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    status = forms.ChoiceField(
        choices=[
            ('scheduled', 'Scheduled'),
            ('en_route', 'En Route'),
        ],
        initial='scheduled',
    )
    notify_driver = forms.BooleanField(required=False, initial=True, help_text='Email the driver about the new assignment.')

    def __init__(self, *args, **kwargs):
        instance = kwargs.pop('instance', None)
        super().__init__(*args, **kwargs)
        driver_qs = User.objects.filter(is_active=True, groups__name='Drivers').order_by('first_name', 'last_name')
        self.fields['driver'].queryset = driver_qs
        self.fields['vehicle'].queryset = Vehicle.objects.filter(active=True).order_by('name')

        self.fields['driver'].widget.attrs.update({'class': 'form-select'})
        self.fields['vehicle'].widget.attrs.update({'class': 'form-select'})
        self.fields['scheduled_date'].widget.attrs.update({'class': 'form-control'})
        self.fields['status'].widget.attrs.update({'class': 'form-select'})
        self.fields['notify_driver'].widget.attrs.update({'class': 'form-check-input'})

        if instance:
            if instance.driver_id:
                self.fields['driver'].initial = instance.driver_id
            if instance.vehicle_id:
                self.fields['vehicle'].initial = instance.vehicle_id
            if instance.scheduled_date:
                self.fields['scheduled_date'].initial = instance.scheduled_date
            self.fields['status'].initial = instance.status if instance.status in {'scheduled', 'en_route'} else 'scheduled'

    def clean(self):
        cleaned = super().clean()
        status = cleaned.get('status')
        scheduled_date = cleaned.get('scheduled_date')
        if status in {'scheduled', 'en_route'} and not scheduled_date:
            raise ValidationError('Please set a scheduled date before dispatching the crew.')
        return cleaned


class DriverStatusUpdateForm(forms.Form):
    BASE_CHOICES = (
        ('en_route', 'Mark En Route'),
        ('completed', 'Mark Completed'),
        ('missed', 'Mark Missed'),
    )

    status = forms.ChoiceField(choices=BASE_CHOICES)
    completion_photo = forms.ImageField(required=False)
    completion_notes = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 3}))

    def __init__(self, *args, **kwargs):
        self.instance = kwargs.pop('instance', None)
        super().__init__(*args, **kwargs)

        if self.instance:
            allowed = []
            current = self.instance.status
            if current in {'scheduled', 'pending'}:
                allowed.append(('en_route', 'Mark En Route'))
            if current in {'scheduled', 'en_route'}:
                allowed.append(('completed', 'Mark Completed'))
            if current in {'scheduled', 'en_route'}:
                allowed.append(('missed', 'Mark Missed'))
            if allowed:
                self.fields['status'].choices = allowed

        self.fields['status'].widget.attrs.update({'class': 'form-select'})
        self.fields['completion_photo'].widget.attrs.update({'class': 'form-control', 'accept': 'image/*'})
        self.fields['completion_notes'].widget.attrs.update({'class': 'form-control', 'placeholder': 'Share any crew notes (access issues, contamination, etc.)'})

    def clean(self):
        cleaned = super().clean()
        status = cleaned.get('status')
        photo = cleaned.get('completion_photo')
        notes = (cleaned.get('completion_notes') or '').strip()

        if status == 'completed' and not photo:
            raise ValidationError('A completion photo is required to mark the pickup as complete.')

        if status == 'missed' and not notes:
            raise ValidationError('Please include a brief note explaining why the pickup was missed.')

        return cleaned
