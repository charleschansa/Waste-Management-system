from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden
from django.contrib import messages
from django.urls import reverse
from django.utils.http import urlencode

from .forms import (
    LoginForm,
    ProfileUpdateForm,
    UserPreferencesForm,
    UserRegisterForm,
    UserRoleForm,
)
from .models import User


def _redirect_for_user(user):
    if user.is_superuser or user.is_admin():
        return redirect('dashboard:home')
    if user.is_driver():
        return redirect('dashboard:driver_home')
    return redirect('dashboard:home')


def register_view(request):
    query_string = urlencode({'tab': 'register'})
    return redirect(f"{reverse('accounts:login')}?{query_string}")


def login_view(request):
    if request.user.is_authenticated:
        return _redirect_for_user(request.user)

    active_tab = request.GET.get('tab', 'login')
    login_form = LoginForm(request, data=request.POST or None)
    register_form = UserRegisterForm()

    if request.method == 'POST':
        form_type = request.POST.get('form_type', 'login')
        if form_type == 'register':
            register_form = UserRegisterForm(request.POST)
            if register_form.is_valid():
                user = register_form.save()
                login(request, user)
                return _redirect_for_user(user)
            active_tab = 'register'
        else:
            login_form = LoginForm(request, data=request.POST)
            if login_form.is_valid():
                user = login_form.get_user()
                login(request, user)
                return _redirect_for_user(user)
            active_tab = 'login'
    else:
        login_form = LoginForm(request)

    context = {
        'login_form': login_form,
        'register_form': register_form,
        'active_tab': active_tab,
    }
    return render(request, 'accounts/login.html', context)


def logout_view(request):
    logout(request)
    return redirect('accounts:login')


@login_required
def profile_view(request):
    user = request.user
    can_edit_role = user.is_superuser or user.is_admin()

    form_type = request.POST.get('form_type') if request.method == 'POST' else None

    profile_form = ProfileUpdateForm(
        data=request.POST if form_type == 'profile' else None,
        files=request.FILES if form_type == 'profile' else None,
        instance=user,
        prefix='profile',
    )

    preferences_form = UserPreferencesForm(
        data=request.POST if form_type == 'preferences' else None,
        instance=user,
        prefix='prefs',
    )

    role_form = None
    if can_edit_role:
        role_form = UserRoleForm(
            data=request.POST if form_type == 'role' else None,
            instance=user,
            prefix='role',
        )

    if request.method == 'POST':
        if form_type == 'profile' and profile_form.is_valid():
            profile_form.save()
            messages.success(request, 'Profile updated successfully.')
            return redirect('accounts:profile')
        if form_type == 'preferences' and preferences_form.is_valid():
            preferences_form.save()
            messages.success(request, 'Preferences saved.')
            return redirect('accounts:profile')
        if form_type == 'role' and can_edit_role and role_form and role_form.is_valid():
            role_form.save()
            messages.success(request, 'Role updated.')
            return redirect('accounts:profile')

    if request.method != 'POST':
        profile_form = ProfileUpdateForm(instance=user, prefix='profile')
        preferences_form = UserPreferencesForm(instance=user, prefix='prefs')
        if can_edit_role:
            role_form = UserRoleForm(instance=user, prefix='role')

    context = {
        'profile_form': profile_form,
        'preferences_form': preferences_form,
        'role_form': role_form,
        'can_edit_role': can_edit_role,
        'profile_form_action': reverse('accounts:profile'),
        'preferences_form_action': reverse('accounts:profile'),
        'role_form_action': reverse('accounts:profile'),
    }
    return render(request, 'accounts/profile.html', context)


@login_required
def manage_users(request):
    if not (request.user.is_superuser or request.user.is_admin()):
        return HttpResponseForbidden('Forbidden')
    users = User.objects.all().order_by('username')
    return render(request, 'accounts/manage_users.html', {'users': users})


@login_required
def toggle_active(request, user_id):
    if not (request.user.is_superuser or request.user.is_admin()):
        return HttpResponseForbidden('Forbidden')
    user = get_object_or_404(User, id=user_id)
    if user == request.user:
        messages.error(request, "You cannot change your own active status.")
        return redirect('accounts:manage')
    user.is_active = not user.is_active
    user.save()
    messages.success(request, f"User {user.username} active={user.is_active}")
    return redirect('accounts:manage')


@login_required
def delete_user(request, user_id):
    if not (request.user.is_superuser or request.user.is_admin()):
        return HttpResponseForbidden('Forbidden')
    user = get_object_or_404(User, id=user_id)
    if user == request.user:
        messages.error(request, "You cannot delete your own account.")
        return redirect('accounts:manage')
    username = user.username
    user.delete()
    messages.success(request, f"User {username} deleted.")
    return redirect('accounts:manage')


@login_required
def set_role(request, user_id, role):
    if not (request.user.is_superuser or request.user.is_admin()):
        return HttpResponseForbidden('Forbidden')
    user = get_object_or_404(User, id=user_id)
    if user == request.user:
        messages.error(request, "You cannot change your own role.")
        return redirect('accounts:manage')
    if role not in dict(User.ROLE_CHOICES):
        messages.error(request, "Invalid role")
        return redirect('accounts:manage')
    user.role = role
    user.save()
    messages.success(request, f"User {user.username} role set to {role}.")
    return redirect('accounts:manage')
