import json
from collections import Counter
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_required
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.text import slugify

from waste.forms import WasteRequestForm
from waste.models import Category, Notification, WasteRequest


def _build_admin_dashboard_context():
    User = get_user_model()

    total_requests = WasteRequest.objects.count()
    completed_requests = WasteRequest.objects.filter(status='completed').count()
    pending_requests = WasteRequest.objects.filter(status='pending').count()
    scheduled_requests = WasteRequest.objects.filter(status='scheduled').count()
    active_users = User.objects.filter(is_active=True).count()

    recent_requests = (
        WasteRequest.objects
        .select_related('user', 'category')
        .order_by('-created_at')[:8]
    )

    category_summary = (
        WasteRequest.objects
        .values('category__name')
        .annotate(total=Count('id'))
        .order_by('-total')
    )
    category_labels = [item['category__name'] or 'Uncategorized' for item in category_summary]
    category_values = [item['total'] for item in category_summary]

    window_start = timezone.now() - timedelta(days=14)
    daily_summary = (
        WasteRequest.objects
        .filter(created_at__gte=window_start)
        .annotate(day=TruncDate('created_at'))
        .values('day')
        .order_by('day')
        .annotate(total=Count('id'))
    )
    daily_labels = [item['day'].strftime('%b %d') if item['day'] else 'Unknown' for item in daily_summary]
    daily_values = [item['total'] for item in daily_summary]

    status_counts = {
        item['status']: item['total']
        for item in WasteRequest.objects.values('status').annotate(total=Count('id'))
    }
    status_breakdown = []
    status_lookup = dict(WasteRequest.STATUS_CHOICES)
    for value, label in WasteRequest.STATUS_CHOICES:
        status_breakdown.append({
            'label': label,
            'value': value,
            'count': status_counts.get(value, 0),
        })
    extra_statuses = set(status_counts.keys()) - set(status_lookup.keys())
    for status in sorted(extra_statuses):
        status_breakdown.append({
            'label': status.replace('_', ' ').title(),
            'value': status,
            'count': status_counts.get(status, 0),
        })

    chart_palette = ['#0d6efd', '#198754', '#20c997', '#38bdf8', '#9333ea', '#1e40af', '#ffc107']

    manage_requests_limit = 200
    manage_requests = list(
        WasteRequest.objects
        .select_related('user', 'category')
        .order_by('-created_at')[:manage_requests_limit]
    )

    status_filters = [
        {'value': value, 'label': label}
        for value, label in WasteRequest.STATUS_CHOICES
    ]
    default_status_values = {value for value, _ in WasteRequest.STATUS_CHOICES}
    for status in sorted(set(status_counts.keys()) - default_status_values):
        status_filters.append({
            'value': status,
            'label': status.replace('_', ' ').title(),
        })

    category_filters = []
    seen_categories = set()
    for name in Category.objects.order_by('name').values_list('name', flat=True):
        label = name or 'Uncategorized'
        slug = slugify(label)
        if slug in seen_categories:
            continue
        seen_categories.add(slug)
        category_filters.append({'value': slug, 'label': label})

    if any(req.category is None for req in manage_requests) and 'uncategorized' not in seen_categories:
        category_filters.append({'value': 'uncategorized', 'label': 'Uncategorized'})

    report_queryset = list(
        WasteRequest.objects
        .select_related('user', 'category')
        .order_by('-created_at')[:500]
    )

    monthly_counter = {}
    waste_type_counter = Counter()
    total_volume_kg = 0.0
    total_volume_bags = 0.0
    report_requests_payload = []

    for req in report_queryset:
        created_at = req.created_at
        month_key = created_at.strftime('%Y-%m') if created_at else 'unknown'
        month_label = created_at.strftime('%b %Y') if created_at else 'Unknown'
        monthly_counter.setdefault(month_key, {'label': month_label, 'total': 0})
        monthly_counter[month_key]['total'] += 1

        waste_label = req.get_waste_type_display() if hasattr(req, 'get_waste_type_display') else req.waste_type
        waste_label = waste_label or 'Unknown'
        waste_type_counter[waste_label] += 1

        if req.quantity is not None:
            value = float(req.quantity)
            if req.quantity_unit == 'kg':
                total_volume_kg += value
            elif req.quantity_unit == 'bags':
                total_volume_bags += value

        category_label = req.category.name if req.category else 'Uncategorized'
        report_requests_payload.append({
            'id': req.id,
            'created_at': created_at.strftime('%Y-%m-%d') if created_at else None,
            'created_at_display': created_at.strftime('%b %d, %Y') if created_at else 'Unknown',
            'month_key': month_key,
            'month_label': month_label,
            'status': req.status,
            'status_label': req.get_status_display() if hasattr(req, 'get_status_display') else req.status,
            'waste_type': req.waste_type,
            'waste_type_label': waste_label,
            'category': category_label,
            'category_slug': slugify(category_label) if category_label else 'uncategorized',
            'quantity': float(req.quantity) if req.quantity is not None else None,
            'quantity_unit': req.quantity_unit,
        })

    def _month_sort_key(item):
        key = item[0]
        if key == 'unknown':
            return (1, key)
        return (0, key)

    monthly_items = sorted(monthly_counter.items(), key=_month_sort_key)
    monthly_labels = [value['label'] for _, value in monthly_items]
    monthly_values = [value['total'] for _, value in monthly_items]

    waste_items = waste_type_counter.most_common()
    waste_labels = [label for label, _ in waste_items]
    waste_values = [count for _, count in waste_items]

    most_common_waste = waste_items[0][0] if waste_items else 'No data'

    volume_parts = []
    if total_volume_kg > 0:
        volume_parts.append(f"{total_volume_kg:,.1f} kg")
    if total_volume_bags > 0:
        volume_parts.append(f"{total_volume_bags:,.0f} bags")
    total_volume_display = ' · '.join(volume_parts) if volume_parts else 'No recorded volume'

    reports_dataset_json = json.dumps({'requests': report_requests_payload}, default=str)
    reports_overview_json = json.dumps({
        'monthly_labels': monthly_labels,
        'monthly_values': monthly_values,
        'waste_labels': waste_labels,
        'waste_values': waste_values,
        'top_waste_type': most_common_waste,
        'total_volume_display': total_volume_display,
        'total_requests': len(report_requests_payload),
    }, default=str)

    report_export_urls = {
        'csv': reverse('waste:download_report', args=['csv']),
        'pdf': reverse('waste:download_report', args=['pdf']),
        'json': reverse('waste:download_report', args=['json']),
    }

    return {
        'total_requests': total_requests,
        'completed_requests': completed_requests,
        'pending_requests': pending_requests,
        'scheduled_requests': scheduled_requests,
        'active_users': active_users,
        'recent_requests': recent_requests,
        'category_chart_json': json.dumps({
            'labels': category_labels,
            'values': category_values,
            'palette': chart_palette,
        }),
        'daily_chart_json': json.dumps({
            'labels': daily_labels,
            'values': daily_values,
        }),
        'status_breakdown': status_breakdown,
        'chart_palette': chart_palette,
        'all_requests': manage_requests,
        'status_filters': status_filters,
        'category_filters': category_filters,
        'reports_dataset_json': reports_dataset_json,
        'reports_overview_json': reports_overview_json,
        'report_export_urls': report_export_urls,
        'is_admin_user': True,
        'can_submit_requests': False,
    }



@login_required
def home(request):
    # compute resident stats
    user = request.user
    if user.is_superuser or user.is_admin():
        return render(request, 'dashboard/admin_dashboard.html', _build_admin_dashboard_context())

    request_queryset = list(
        WasteRequest.objects
        .filter(user=user)
        .select_related('category')
        .order_by('-created_at')
    )

    status_counter = Counter(req.status for req in request_queryset)
    total = len(request_queryset)
    pending = status_counter.get('pending', 0)
    completed = status_counter.get('completed', 0)
    recent_requests = request_queryset[:5]

    category_counter = Counter(
        (req.category.name if req.category else 'Uncategorized')
        for req in request_queryset
    )
    category_items = sorted(category_counter.items(), key=lambda item: item[0])
    category_labels = [label for label, _ in category_items]
    category_values = [count for _, count in category_items]

    completion_pct = round((completed / total) * 100) if total else 0
    pending_pct = round((pending / total) * 100) if total else 0

    # recent notifications visible only if last_login rules allow (context processor handles show_notifications)
    recent_notifications = Notification.objects.filter(user=user).order_by('-created_at')[:5]

    status_lookup = {value: label for value, label in WasteRequest.STATUS_CHOICES}
    statuses_in_data = set(status_counter.keys())
    request_status_filters = []
    for value, label in WasteRequest.STATUS_CHOICES:
        if value in statuses_in_data:
            request_status_filters.append({'value': value, 'label': label})
    for value in sorted(statuses_in_data - set(status_lookup.keys())):
        request_status_filters.append({
            'value': value,
            'label': value.replace('_', ' ').title(),
        })

    is_admin_user = user.is_superuser or user.is_admin()

    return render(request, 'dashboard/user_dashboard.html', {
        'total_requests': total,
        'pending_requests': pending,
        'completed_requests': completed,
        'recent_requests': recent_requests,
        'recent_notifications': recent_notifications,
        'can_view_reports': is_admin_user,
        'category_chart_json': json.dumps({
            'labels': category_labels,
            'values': category_values,
        }),
        'has_category_data': bool(category_values),
        'completion_pct': completion_pct,
        'pending_pct': pending_pct,
        'form': WasteRequestForm(),
        'my_requests': request_queryset,
        'request_status_filters': request_status_filters,
        'is_admin_user': is_admin_user,
        'can_submit_requests': not is_admin_user,
    })


@login_required
def admin_home(request):
    return redirect('dashboard:home')


@login_required
def driver_home(request):
    user = request.user
    if not (user.is_superuser or user.is_driver()):
        return redirect('dashboard:home')

    assigned = WasteRequest.objects.filter(driver=user).select_related('user', 'category').order_by('-scheduled_date', '-created_at')
    pending_count = assigned.filter(status='pending').count()
    scheduled_count = assigned.filter(status='scheduled').count()
    completed_count = assigned.filter(status='completed').count()

    upcoming = assigned.filter(status='scheduled').order_by('scheduled_date', '-created_at')[:5]
    recent_activity = assigned[:5]

    return render(request, 'dashboard/driver_home.html', {
        'pending_count': pending_count,
        'scheduled_count': scheduled_count,
        'completed_count': completed_count,
        'upcoming': upcoming,
        'recent_activity': recent_activity,
    })
