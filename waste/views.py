import csv
import json
from collections import defaultdict
from datetime import timedelta
from urllib.parse import quote_plus

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.mail import send_mail
from django.db.models import Count, Q
from django.db.models.functions import TruncMonth
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from reportlab.pdfgen import canvas

from .forms import (
    DriverAssignmentForm,
    DriverStatusUpdateForm,
    ReportForm,
    ScheduleForm,
    WasteRequestForm,
)
from .models import Category, Notification, Vehicle, WasteRequest


User = get_user_model()


def _notify_user_via_email(user, subject, message):
    """Send an email if the user has a valid email address configured."""
    email_address = getattr(user, 'email', None)
    if not email_address:
        return
    send_mail(
        subject=subject,
        message=message,
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[email_address],
        fail_silently=True,
    )


def _build_report_queryset(request):
    form = ReportForm(request.GET or None)
    qs = WasteRequest.objects.select_related('user', 'category').order_by('-created_at')
    if form.is_valid():
        start = form.cleaned_data.get('start_date')
        end = form.cleaned_data.get('end_date')
        status = form.cleaned_data.get('status')
        if start:
            qs = qs.filter(created_at__date__gte=start)
        if end:
            qs = qs.filter(created_at__date__lte=end)
        if status:
            qs = qs.filter(status=status)
    return form, qs


def _serialize_requests(qs):
    rows = []
    for r in qs:
        status_getter = getattr(r, 'get_status_display', None)
        status_display = status_getter() if callable(status_getter) else getattr(r, 'status', '')

        user_display = ''
        user_obj = getattr(r, 'user', None)
        if user_obj:
            user_display = (
                user_obj.get_full_name()
                or getattr(user_obj, 'email', '')
                or getattr(user_obj, 'username', '')
            )

        scheduled_value = getattr(r, 'scheduled_date', None)
        created_value = getattr(r, 'created_at', None)
        lat_value = getattr(r, 'latitude', None)
        lng_value = getattr(r, 'longitude', None)

        waste_type_getter = getattr(r, 'get_waste_type_display', None)
        waste_type_display = waste_type_getter() if callable(waste_type_getter) else getattr(r, 'waste_type', '')

        rows.append({
            'id': r.id,
            'user': user_display,
            'category': r.category.name if getattr(r, 'category', None) else '',
            'location': getattr(r, 'location', ''),
            'status': status_display,
            'scheduled_date': scheduled_value.strftime('%Y-%m-%d') if scheduled_value else '',
            'created_at': created_value.strftime('%Y-%m-%d %H:%M') if created_value else '',
            'latitude': float(lat_value) if lat_value is not None else None,
            'longitude': float(lng_value) if lng_value is not None else None,
            'waste_type': waste_type_display,
        })
    return rows


@login_required
def request_detail(request, pk):
    wr = get_object_or_404(WasteRequest, pk=pk)
    # permissions: residents see own, admins see all
    if not (request.user.is_superuser or request.user.is_admin() or wr.user == request.user):
        return render(request, '403.html', status=403)
    return render(request, 'waste/detail.html', {'r': wr})


@login_required
def admin_requests(request):
    if not (request.user.is_superuser or request.user.is_admin()):
        return render(request, '403.html', status=403)

    waste_type = request.GET.get('waste_type', '')
    status = request.GET.get('status', '')

    filters = Q()
    if waste_type:
        filters &= Q(waste_type=waste_type)
    if status:
        filters &= Q(status=status)

    requests_qs = (
        WasteRequest.objects
        .filter(filters)
        .select_related('user', 'category', 'driver', 'vehicle')
        .order_by('-created_at')
    )

    status_summary = list(
        requests_qs
        .values('status')
        .annotate(total=Count('id'))
        .order_by('status')
    )

    status_labels = dict(WasteRequest.STATUS_CHOICES)
    for bucket in status_summary:
        raw = bucket['status']
        bucket['label'] = status_labels.get(raw, raw.replace('_', ' ').title())

    context = {
        'requests': requests_qs,
        'status_summary': status_summary,
        'waste_type_filter_value': waste_type,
        'status_filter_value': status,
    }
    return render(request, 'waste/admin_requests.html', context)


@login_required
def schedule_request(request, pk):
    if not (request.user.is_superuser or request.user.is_admin()):
        return render(request, '403.html', status=403)
    wr = get_object_or_404(WasteRequest, pk=pk)
    if request.method == 'POST':
        form = ScheduleForm(request.POST)
        if form.is_valid():
            wr.scheduled_date = form.cleaned_data.get('scheduled_date')
            wr.status = form.cleaned_data.get('status') or wr.status
            wr.save()
            # create in-app notification
            Notification.objects.create(user=wr.user, message=f"Your request #{wr.id} has been {wr.status}. Scheduled: {wr.scheduled_date}")
            _notify_user_via_email(
                wr.user,
                subject=f"Your waste request #{wr.id} status updated",
                message=(
                    f"Hello {wr.user.get_full_name() or wr.user.username},\n\n"
                    f"The status of your waste pickup request #{wr.id} is now '{wr.get_status_display()}'.\n"
                    f"Scheduled date: {wr.scheduled_date or 'To be determined'}.\n\n"
                    "Thank you for using the Waste Management System."
                ),
            )
            messages.success(request, 'Request updated and user notified.')
            return redirect('waste:admin_list')
    else:
        form = ScheduleForm(initial={'scheduled_date': wr.scheduled_date, 'status': wr.status})
    return render(request, 'waste/schedule.html', {'r': wr, 'form': form})


@login_required
def approve_request(request, pk):
    if not (request.user.is_superuser or request.user.is_admin()):
        return render(request, '403.html', status=403)

    wr = get_object_or_404(WasteRequest, pk=pk)

    if wr.status != 'pending':
        messages.info(request, f'Request #{wr.id} is already {wr.get_status_display().lower()} and cannot be approved again.')
        return redirect(request.META.get('HTTP_REFERER') or 'dashboard:home')

    wr.status = 'scheduled'
    if getattr(wr, 'tracking_status', None) == 'created':
        wr.tracking_status = 'in_progress'
    wr.save(update_fields=['status', 'tracking_status'])

    Notification.objects.create(
        user=wr.user,
        message=f'Your waste request #{wr.id} has been approved and scheduled for pickup. We will notify you once a driver is assigned.'
    )

    _notify_user_via_email(
        wr.user,
        subject=f'Waste request #{wr.id} approved',
        message=(
            f"Hello {wr.user.get_full_name() or wr.user.username},\n\n"
            "Good news! Your waste pickup request has been approved and is moving into scheduling.\n"
            "We will notify you once a pickup time has been set.\n\n"
            "Waste Management Team"
        ),
    )

    messages.success(request, f'Request #{wr.id} has been approved.')
    return redirect(request.META.get('HTTP_REFERER') or 'dashboard:home')


@login_required
def mark_notification_read(request, pk):
    n = get_object_or_404(Notification, pk=pk, user=request.user)
    n.read = True
    n.save()
    return redirect(request.META.get('HTTP_REFERER','/'))


@login_required
def notifications_list(request):
    qs = Notification.objects.filter(user=request.user).order_by('-created_at')
    status = request.GET.get('status')
    show_all = request.GET.get('all') == '1'
    # default: if user has a last_login, show only notifications created at or before last_login
    if not show_all and request.user.last_login:
        qs = qs.filter(created_at__lte=request.user.last_login)
    # simple filter by read/unread
    if status == 'unread':
        qs = qs.filter(read=False)
    elif status == 'read':
        qs = qs.filter(read=True)
    return render(request, 'waste/notifications.html', {'notifications': qs})


@login_required
def create_request(request):
    is_ajax = request.headers.get('X-Requested-With') == 'XMLHttpRequest'
    if request.user.is_superuser or request.user.is_admin():
        error_message = 'Administrators cannot create pickup requests.'
        if is_ajax:
            return JsonResponse({'success': False, 'errors': {'__all__': [error_message]}}, status=403)
        messages.warning(request, error_message)
        return redirect('dashboard:home')
    if request.method == 'POST':
        form = WasteRequestForm(request.POST, request.FILES)
        if form.is_valid():
            wr = form.save(commit=False)
            wr.user = request.user
            wr.save()
            Notification.objects.create(
                user=request.user,
                message=f'We received your waste pickup request #{wr.id}. We will review it shortly.'
            )
            _notify_user_via_email(
                request.user,
                subject=f'Waste pickup request #{wr.id} received',
                message=(
                    f"Hello {request.user.get_full_name() or request.user.username},\n\n"
                    "Thanks for submitting a waste pickup request. Here is a quick summary:\n"
                    f" - Category: {wr.category.name if wr.category else 'Uncategorized'}\n"
                    f" - Waste type: {wr.get_waste_type_display()}\n"
                    f" - Location: {wr.location or 'Not provided'}\n"
                    f" - Preferred date: {wr.scheduled_date or 'Not provided'}\n"
                    f" - Preferred time: {wr.preferred_time or 'Not provided'}\n\n"
                    "We will keep you updated as the request progresses."
                ),
            )
            if is_ajax:
                return JsonResponse({
                    'success': True,
                    'message': 'Waste pickup request submitted successfully.',
                    'redirect': reverse('dashboard:home'),
                })
            return redirect('waste:list_requests')
        if is_ajax:
            return JsonResponse({
                'success': False,
                'errors': form.errors,
            }, status=400)
    else:
        form = WasteRequestForm()
    if is_ajax:
        return JsonResponse({'success': False, 'errors': {'__all__': ['Invalid request method.']}}, status=405)
    return render(request, 'waste/create_request.html', {'form': form})


@login_required
def list_requests(request):
    if request.user.is_superuser or request.user.is_admin():
        qs = WasteRequest.objects.all()
    else:
        qs = WasteRequest.objects.filter(user=request.user)
    return render(request, 'waste/list_requests.html', {'requests': qs})


@login_required
def my_requests(request):
    requests = WasteRequest.objects.filter(user=request.user).order_by('-created_at')
    return render(request, 'waste/my_requests.html', {'requests': requests})


@login_required
def generate_report(request):
    # admin-only
    if not (request.user.is_superuser or request.user.is_admin()):
        return render(request, '403.html', status=403)

    form, qs = _build_report_queryset(request)
    report_formats = [
        {
            'key': 'csv',
            'label': 'CSV spreadsheet',
            'description': 'Open the raw data in Excel or Google Sheets.'
        },
        {
            'key': 'pdf',
            'label': 'PDF summary',
            'description': 'Share a printable snapshot with stakeholders.'
        },
        {
            'key': 'json',
            'label': 'JSON export',
            'description': 'Integrate the dataset into other systems or scripts.'
        },
    ]
    status_summary = list(qs.values('status').order_by('status').annotate(total=Count('id')))
    category_summary = list(qs.values('category__name').order_by('category__name').annotate(total=Count('id')))
    monthly_summary = list(
        qs.annotate(month=TruncMonth('created_at'))
        .values('month')
        .order_by('month')
        .annotate(total=Count('id'))
    )

    def _normalize_status(label):
        if not label:
            return 'Unknown'
        return str(label).replace('_', ' ').title()

    status_labels = [_normalize_status(item['status']) for item in status_summary]
    status_values = [item['total'] for item in status_summary]

    category_labels = [item['category__name'] or 'Uncategorized' for item in category_summary]
    category_values = [item['total'] for item in category_summary]

    month_labels = [item['month'].strftime('%b %Y') if item['month'] else 'Unknown' for item in monthly_summary]
    month_values = [item['total'] for item in monthly_summary]

    chart_data = {
        'status': {
            'labels': status_labels,
            'values': status_values,
        },
        'category': {
            'labels': category_labels,
            'values': category_values,
        },
        'monthly': {
            'labels': month_labels,
            'values': month_values,
        },
    }

    has_chart_data = any(chart_data['status']['values']) or any(chart_data['category']['values']) or any(chart_data['monthly']['values'])

    preview_rows = _serialize_requests(qs[:25])
    query_params = request.GET.copy()
    query_params.pop('format', None)
    map_points = []
    for req in qs:
        lat_val = getattr(req, 'latitude', None)
        lng_val = getattr(req, 'longitude', None)
        if lat_val is None or lng_val is None:
            continue
        map_points.append({
            'id': req.id,
            'lat': float(lat_val),
            'lng': float(lng_val),
            'status': getattr(req, 'get_status_display', lambda: req.status)(),
            'category': req.category.name if getattr(req, 'category', None) else 'Uncategorized',
            'waste_type': getattr(req, 'get_waste_type_display', lambda: req.waste_type)(),
            'location': req.location,
            'created_at': req.created_at.strftime('%Y-%m-%d %H:%M') if getattr(req, 'created_at', None) else '',
        })
    context = {
        'form': form,
        'count': qs.count(),
        'report_formats': report_formats,
        'preview_rows': preview_rows,
        'query_string': query_params.urlencode(),
        'chart_data_json': json.dumps(chart_data),
        'has_chart_data': has_chart_data,
        'map_points_json': json.dumps(map_points),
        'has_map_points': bool(map_points),
    }
    return render(request, 'waste/report.html', context)


@login_required
def pickup_map(request):
    if not (request.user.is_superuser or request.user.is_admin()):
        return render(request, '403.html', status=403)

    pending_qs = (
        WasteRequest.objects
        .filter(status__in=['pending', 'scheduled'])
        .exclude(latitude__isnull=True)
        .exclude(longitude__isnull=True)
        .select_related('user', 'category')
        .order_by('-scheduled_date', '-created_at')
    )

    map_points = []
    for req in pending_qs:
        try:
            lat = float(req.latitude)
            lng = float(req.longitude)
        except (TypeError, ValueError):
            continue

        user_display = req.user.get_full_name() or req.user.username
        popup_date = req.scheduled_date.strftime('%Y-%m-%d') if req.scheduled_date else req.created_at.strftime('%Y-%m-%d')

        map_points.append({
            'id': req.id,
            'lat': lat,
            'lng': lng,
            'user': user_display,
            'status': req.get_status_display(),
            'category': req.category.name if req.category else 'Uncategorized',
            'waste_type': req.get_waste_type_display(),
            'scheduled_date': req.scheduled_date.strftime('%Y-%m-%d') if req.scheduled_date else None,
            'created_at': req.created_at.strftime('%Y-%m-%d %H:%M'),
            'location': req.location,
            'display_date': popup_date,
        })

    status_summary_raw = (
        WasteRequest.objects
        .filter(status__in=['pending', 'scheduled'])
        .values('status')
        .annotate(total=Count('id'))
    )
    status_summary = {item['status']: item['total'] for item in status_summary_raw}

    default_center = {
        'lat': -12.285,
        'lng': 33.178,
        'zoom': 13,
    }

    context = {
        'map_points_json': json.dumps(map_points),
        'has_map_points': bool(map_points),
        'default_center_json': json.dumps(default_center),
        'pending_total': status_summary.get('pending', 0),
        'scheduled_total': status_summary.get('scheduled', 0),
    }
    return render(request, 'waste/pickup_map.html', context)


@login_required
def hotspot_analytics(request):
    if not (request.user.is_superuser or request.user.is_admin()):
        return render(request, '403.html', status=403)

    qs = (
        WasteRequest.objects
        .exclude(latitude__isnull=True)
        .exclude(longitude__isnull=True)
        .select_related('category')
        .order_by('-created_at')
    )

    map_points = []
    latitudes = []
    longitudes = []
    zone_week_counts = defaultdict(int)
    zone_totals = defaultdict(int)
    weekly_totals = defaultdict(int)

    for req in qs:
        try:
            lat = float(req.latitude)
            lng = float(req.longitude)
        except (TypeError, ValueError):
            continue

        latitudes.append(lat)
        longitudes.append(lng)

        category_label = req.category.name if req.category else 'Uncategorized'
        status_label = req.get_status_display() if hasattr(req, 'get_status_display') else req.status

        created_at = req.created_at
        if created_at is None:
            continue
        created_local = timezone.localtime(created_at) if timezone.is_aware(created_at) else created_at
        week_start = (created_local - timedelta(days=created_local.weekday())).date()
        week_label = week_start.strftime('%Y-%m-%d')

        zone_key = (round(lat, 2), round(lng, 2))
        zone_label = f"{zone_key[0]:.2f}, {zone_key[1]:.2f}"

        map_points.append({
            'id': req.id,
            'lat': lat,
            'lng': lng,
            'status': status_label,
            'category': category_label,
            'week': week_label,
            'created_at': created_local.strftime('%Y-%m-%d %H:%M'),
        })

        zone_week_counts[(zone_label, week_label)] += 1
        zone_totals[zone_label] += 1
        weekly_totals[week_label] += 1

    default_center = {
        'lat': sum(latitudes) / len(latitudes) if latitudes else -12.285,
        'lng': sum(longitudes) / len(longitudes) if longitudes else 33.178,
        'zoom': 12 if latitudes else 5,
    }

    weekly_stats = [
        {'zone': zone, 'week': week, 'total': total}
        for (zone, week), total in zone_week_counts.items()
    ]
    weekly_stats.sort(key=lambda item: (item['week'], -item['total'], item['zone']))

    top_zones = [
        {'zone': zone, 'total': total}
        for zone, total in sorted(zone_totals.items(), key=lambda pair: pair[1], reverse=True)[:5]
    ]

    weekly_series = [
        {'week': week, 'total': total}
        for week, total in sorted(weekly_totals.items())
    ]

    context = {
        'map_points_json': json.dumps(map_points),
        'has_map_points': bool(map_points),
        'default_center_json': json.dumps(default_center),
        'weekly_stats': weekly_stats,
        'top_zones': top_zones,
        'weekly_series': weekly_series,
        'total_points': len(map_points),
    }
    return render(request, 'waste/hotspot_analytics.html', context)


@login_required
def cancel_request(request, pk):
    wr = get_object_or_404(WasteRequest, pk=pk, user=request.user, status='pending')
    wr.status = 'cancelled'
    wr.save()
    messages.success(request, f"Request #{wr.id} has been cancelled.")
    return HttpResponseRedirect(reverse('waste:my_requests'))


@login_required
def track_request(request, pk):
    wr = get_object_or_404(WasteRequest, pk=pk, user=request.user)
    return JsonResponse({
        'id': wr.id,
        'status': wr.tracking_status,
        'driver': wr.driver.get_full_name() if wr.driver else None,
        'scheduled_date': wr.scheduled_date
    })


@login_required
def assign_driver(request, pk):
    if not (request.user.is_superuser or request.user.is_admin()):
        return render(request, '403.html', status=403)

    wr = get_object_or_404(WasteRequest, pk=pk)
    form = DriverAssignmentForm(request.POST or None, instance=wr)

    if request.method == 'POST' and form.is_valid():
        driver = form.cleaned_data['driver']
        vehicle = form.cleaned_data['vehicle']
        scheduled_date = form.cleaned_data['scheduled_date']
        desired_status = form.cleaned_data['status']
        notify_driver = form.cleaned_data['notify_driver']

        wr.driver = driver
        wr.vehicle = vehicle
        wr.scheduled_date = scheduled_date
        wr.tracking_status = 'in_progress'

        if desired_status == 'en_route':
            wr.status = 'en_route'
            wr.en_route_at = timezone.now()
            wr.missed_at = None
        else:
            wr.status = 'scheduled'
            wr.en_route_at = None
            wr.missed_at = None

        wr.save(update_fields=[
            'driver',
            'vehicle',
            'scheduled_date',
            'tracking_status',
            'status',
            'en_route_at',
            'missed_at',
        ])

        Notification.objects.create(
            user=wr.user,
            message=(
                f"Crew assigned for request #{wr.id}. "
                f"{driver.get_full_name() or driver.username} will handle the pickup."
            ),
        )

        _notify_user_via_email(
            wr.user,
            subject=f"Waste request #{wr.id} scheduled",
            message=(
                f"Hello {wr.user.get_full_name() or wr.user.username},\n\n"
                "Your waste pickup is now scheduled. The assigned driver is "
                f"{driver.get_full_name() or driver.username}."
                f" Scheduled date: {scheduled_date.strftime('%Y-%m-%d') if scheduled_date else 'TBD'}.\n\n"
                "We will keep you posted on further updates."
            ),
        )

        if notify_driver:
            Notification.objects.create(
                user=driver,
                message=(
                    f"You have been assigned to waste request #{wr.id}. "
                    f"Vehicle: {vehicle.name if vehicle else 'TBD'}."
                ),
            )
            _notify_user_via_email(
                driver,
                subject=f"New pickup assignment #{wr.id}",
                message=(
                    f"Hi {driver.get_full_name() or driver.username},\n\n"
                    "A new waste pickup has been assigned to you. Please review the details in your driver dashboard."
                ),
            )

        messages.success(request, f"Assignment updated for request #{wr.id}.")
        return redirect('waste:admin_requests')

    return render(request, 'waste/assign_driver.html', {'form': form, 'waste_request': wr})


@login_required
def mark_completed(request, pk):
    if not (request.user.is_superuser or request.user.is_admin()):
        return render(request, '403.html', status=403)

    wr = get_object_or_404(WasteRequest, pk=pk)
    wr.mark_completed()
    messages.success(request, f"Request #{wr.id} has been marked as completed.")
    return redirect('waste:admin_requests')


@login_required
def update_request_status(request, pk, action):
    if not (request.user.is_superuser or request.user.is_admin()):
        return render(request, '403.html', status=403)

    if request.method != 'POST':
        return HttpResponse(status=405)

    wr = get_object_or_404(WasteRequest, pk=pk)
    driver = wr.driver

    if action == 'en_route':
        wr.status = 'en_route'
        wr.tracking_status = 'in_progress'
        wr.en_route_at = timezone.now()
        wr.save(update_fields=['status', 'tracking_status', 'en_route_at'])
        resident_message = f"Your pickup request #{wr.id} is now en route."
        admin_feedback = 'marked as en route'
    elif action == 'missed':
        wr.mark_missed(reason='Marked missed from admin dashboard.')
        resident_message = f"We could not complete request #{wr.id}. The team marked it as missed."
        admin_feedback = 'flagged as missed'
    elif action == 'completed':
        wr.mark_completed()
        resident_message = f"Your waste request #{wr.id} has been completed."
        admin_feedback = 'marked as completed'
    else:
        messages.error(request, 'Unsupported status change request.')
        return redirect('waste:admin_requests')

    Notification.objects.create(user=wr.user, message=resident_message)
    _notify_user_via_email(
        wr.user,
        subject=f"Waste request #{wr.id} update",
        message=resident_message,
    )

    if driver:
        Notification.objects.create(
            user=driver,
            message=f"Dispatcher {request.user.get_full_name() or request.user.username} {admin_feedback} for request #{wr.id}.",
        )

    messages.success(request, f"Request #{wr.id} {admin_feedback}.")
    return redirect('waste:admin_requests')


@login_required
def driver_request_detail(request, pk):
    wr = get_object_or_404(WasteRequest, pk=pk)
    if not (request.user.is_superuser or wr.driver_id == request.user.id):
        return render(request, '403.html', status=403)

    if request.method == 'POST':
        form = DriverStatusUpdateForm(request.POST, request.FILES, instance=wr)
        if form.is_valid():
            status_option = form.cleaned_data['status']
            photo = form.cleaned_data.get('completion_photo')
            notes = (form.cleaned_data.get('completion_notes') or '').strip()

            if status_option == 'en_route':
                wr.status = 'en_route'
                wr.tracking_status = 'in_progress'
                wr.en_route_at = timezone.now()
                wr.save(update_fields=['status', 'tracking_status', 'en_route_at'])
                resident_message = f"Driver is en route for request #{wr.id}."
                flash_message = 'Marked as en route.'
            elif status_option == 'completed':
                if photo:
                    wr.completion_photo = photo
                wr.completion_notes = notes
                wr.mark_completed()
                resident_message = f"Pickup #{wr.id} has been completed."
                flash_message = 'Marked as completed.'
            elif status_option == 'missed':
                wr.completion_notes = notes
                wr.mark_missed(reason=notes)
                resident_message = f"Pickup #{wr.id} was missed. Reason: {notes or 'See dashboard for details.'}"
                flash_message = 'Flagged as missed.'
            else:
                messages.error(request, 'Unsupported status update.')
                return redirect('dashboard:driver_home')

            Notification.objects.create(user=wr.user, message=resident_message)
            _notify_user_via_email(
                wr.user,
                subject=f"Waste request #{wr.id} update",
                message=resident_message,
            )

            messages.success(request, flash_message)
            return redirect('dashboard:driver_home')
    else:
        form = DriverStatusUpdateForm(instance=wr, initial={'completion_notes': wr.completion_notes})

    if wr.latitude is not None and wr.longitude is not None:
        destination = f"{float(wr.latitude)},{float(wr.longitude)}"
        has_coordinates = True
    else:
        destination = wr.location
        has_coordinates = False

    directions_url = f"https://www.google.com/maps/dir/?api=1&destination={quote_plus(destination)}"
    map_lat = float(wr.latitude) if wr.latitude is not None else None
    map_lng = float(wr.longitude) if wr.longitude is not None else None

    context = {
        'request_obj': wr,
        'form': form,
        'directions_url': directions_url,
        'has_coordinates': has_coordinates,
        'map_lat': map_lat,
        'map_lng': map_lng,
    }
    return render(request, 'dashboard/driver_request_detail.html', context)


def is_admin(user):
    return user.is_authenticated and user.is_staff

@login_required
@user_passes_test(is_admin)
def manage_waste_types(request):
    categories = []  # Replace with actual query to fetch categories from the database
    return render(request, 'manage_waste_types.html', {'categories': categories})


@login_required
def notifications(request):
    # Resident View: Fetch notifications from Django messages
    if not request.user.is_staff and not request.user.groups.filter(name='Drivers').exists():
        # Notifications for residents are handled via Django messages
        pass

    # Admin View: Handle notification form submission
    if request.user.is_staff and request.method == 'POST':
        recipient_id = request.POST.get('recipient')
        message = request.POST.get('message')

        if recipient_id == 'all':
            # Send notification to all users
            users = User.objects.all()
        else:
            # Send notification to a specific user
            users = User.objects.filter(id=recipient_id)

        for user in users:
            messages.info(request, f"Notification sent to {user.get_full_name()}: {message}")

        return redirect('waste:notifications')

    # Driver View: Fetch assigned requests
    is_driver = request.user.groups.filter(name='Drivers').exists()
    assigned_requests = []
    if is_driver:
        assigned_requests = WasteRequest.objects.filter(driver=request.user, status='scheduled')

    return render(request, 'notifications.html', {
        'assigned_requests': assigned_requests,
        'residents': User.objects.filter(groups__name='Residents'),
        'is_driver': is_driver
    })


@login_required
def download_report(request, format):
    if not (request.user.is_superuser or request.user.is_admin()):
        return render(request, '403.html', status=403)

    form, qs = _build_report_queryset(request)
    rows = _serialize_requests(qs)
    filename_base = 'waste_requests_report'

    if format == 'csv':
        response = HttpResponse(content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="{filename_base}.csv"'
        writer = csv.writer(response)
        writer.writerow([
            'ID',
            'Customer',
            'Category',
            'Waste Type',
            'Location',
            'Status',
            'Scheduled Date',
            'Created At',
            'Latitude',
            'Longitude',
        ])
        for row in rows:
            writer.writerow([
                row['id'],
                row['user'],
                row['category'],
                row['waste_type'],
                row['location'],
                row['status'],
                row['scheduled_date'],
                row['created_at'],
                row['latitude'] if row['latitude'] is not None else '',
                row['longitude'] if row['longitude'] is not None else '',
            ])
        return response

    if format == 'pdf':
        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="{filename_base}.pdf"'
        pdf = canvas.Canvas(response)
        pdf.setTitle("Waste Requests Report")
        y = 800
        pdf.drawString(50, y, "Waste Requests Report")
        y -= 24
        pdf.drawString(50, y, f"Total requests: {len(rows)}")
        y -= 30
        status_summary = qs.values('status').order_by('status').annotate(total=Count('status'))
        if status_summary:
            pdf.drawString(50, y, "Status breakdown:")
            y -= 20
            for item in status_summary:
                label = (item['status'] or 'unknown').replace('_', ' ').title()
                pdf.drawString(70, y, f"{label}: {item['total']}")
                y -= 18
                if y < 60:
                    pdf.showPage()
                    y = 800
        if rows:
            if y < 140:
                pdf.showPage()
                y = 800
            pdf.drawString(50, y, "Recent requests:")
            y -= 20
            for row in rows[:20]:
                waste_label = row['waste_type'] or 'N/A'
                line = f"#{row['id']} {row['status']} - {row['location']} ({waste_label})"
                pdf.drawString(70, y, line[:95])
                y -= 18
                if y < 60:
                    pdf.showPage()
                    y = 800
        pdf.save()
        return response

    if format == 'json':
        payload = json.dumps(rows, default=str)
        response = HttpResponse(payload, content_type='application/json')
        response['Content-Disposition'] = f'attachment; filename="{filename_base}.json"'
        return response

    return HttpResponse('Invalid format', status=400)
