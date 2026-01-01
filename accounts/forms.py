from django import forms
from django.contrib.auth.forms import UserCreationForm, AuthenticationForm
from django.contrib.auth.models import Group

from .models import User


class UserRegisterForm(UserCreationForm):
    ROLE_CHOICES = (
        ('resident', 'Resident'),
        ('driver', 'Driver'),
        ('admin', 'Administrator'),
    )

    role_selection = forms.ChoiceField(
        choices=ROLE_CHOICES,
        label='Register as',
        widget=forms.Select(attrs={'class': 'form-select'})
    )

    class Meta:
        model = User
        fields = ('username', 'email', 'password1', 'password2')

    def save(self, commit=True):
        user = super().save(commit=False)
        selected_role = self.cleaned_data.get('role_selection', 'resident')

        user.role = 'admin' if selected_role == 'admin' else 'resident'
        user.is_staff = selected_role == 'admin'

        if commit:
            user.save()
            self._assign_groups(user, selected_role)
        else:
            self._post_save_role = selected_role
        return user

    def _assign_groups(self, user, selected_role):
        drivers_group = Group.objects.filter(name='Drivers').first()
        if selected_role == 'driver':
            if not drivers_group:
                drivers_group, _ = Group.objects.get_or_create(name='Drivers')
            user.groups.add(drivers_group)
        else:
            if drivers_group:
                user.groups.remove(drivers_group)

    def save_m2m(self):
        super().save_m2m()
        selected_role = getattr(self, '_post_save_role', None)
        if selected_role:
            self._assign_groups(self.instance, selected_role)
            delattr(self, '_post_save_role')


class LoginForm(AuthenticationForm):
    pass


class ProfileUpdateForm(forms.ModelForm):
    class Meta:
        model = User
        fields = (
            'first_name',
            'last_name',
            'email',
            'phone_number',
            'job_title',
            'bio',
            'profile_picture',
        )
        widgets = {
            'first_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'First name'}),
            'last_name': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Last name'}),
            'email': forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'name@example.com'}),
            'phone_number': forms.TextInput(attrs={'class': 'form-control', 'placeholder': '+265 123 456 789'}),
            'job_title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'e.g. Operations Manager'}),
            'bio': forms.Textarea(attrs={'class': 'form-control', 'rows': 4, 'placeholder': 'Tell us a little about yourself...'}),
            'profile_picture': forms.ClearableFileInput(attrs={'class': 'form-control', 'accept': 'image/*'}),
        }


class UserPreferencesForm(forms.ModelForm):
    class Meta:
        model = User
        fields = (
            'notify_email',
            'notify_sms',
            'dashboard_theme',
        )
        widgets = {
            'dashboard_theme': forms.Select(attrs={'class': 'form-select'}),
        }

    notify_email = forms.BooleanField(
        required=False,
        label='Email alerts for assignments and status changes',
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input', 'role': 'switch'}),
    )
    notify_sms = forms.BooleanField(
        required=False,
        label='SMS notifications for urgent updates',
        widget=forms.CheckboxInput(attrs={'class': 'form-check-input', 'role': 'switch'}),
    )


class UserRoleForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ('role',)
        widgets = {
            'role': forms.Select(attrs={'class': 'form-select'}),
        }
