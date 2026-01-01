from .models import Notification


def notifications(request):
    """Provide unread notifications filtered so they only appear after the user has re-logged-in.

    Rules:
    - Do not show notifications on the login or register pages.
    - Only include notifications with created_at <= user.last_login (so notifications created during the current session
      won't be visible until the next login). If user.last_login is None, include all existing notifications.
    """
    if not request.user.is_authenticated:
        return {'show_notifications': False}

    # hide on auth pages
    hide_paths = ['/accounts/login/', '/accounts/register/']
    if request.path in hide_paths:
        return {'show_notifications': False, 'unread_notifications_count': 0, 'unread_notifications': []}

    qs = Notification.objects.filter(user=request.user, read=False).order_by('-created_at')
    last = request.user.last_login
    if last:
        qs = qs.filter(created_at__lte=last)

    return {
        'show_notifications': True,
        'unread_notifications_count': qs.count(),
        'unread_notifications': qs,
    }
