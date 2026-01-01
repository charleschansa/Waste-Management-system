from django.urls import path
from . import views

app_name = 'waste'

urlpatterns = [
    path('create/', views.create_request, name='create_request'),
    path('list/', views.list_requests, name='list_requests'),
    path('detail/<int:pk>/', views.request_detail, name='request_detail'),
    path('admin/requests/', views.admin_requests, name='admin_requests'),
    path('admin/requests/<int:pk>/<str:action>/', views.update_request_status, name='update_request_status'),
    path('admin/approve/<int:pk>/', views.approve_request, name='approve_request'),
    path('admin/schedule/<int:pk>/', views.schedule_request, name='schedule_request'),
    path('admin/hotspots/', views.hotspot_analytics, name='hotspot_analytics'),
    path('admin/reports/', views.generate_report, name='generate_report'),
    path('reports/', views.generate_report, name='reports'),
    path('map/', views.pickup_map, name='pickup_map'),
    path('notification/read/<int:pk>/', views.mark_notification_read, name='mark_notification'),
    path('notifications/', views.notifications, name='notifications'),
    path('submit_request/', views.create_request, name='submit_request'),
    path('my_requests/', views.my_requests, name='my_requests'),
    path('cancel_request/<int:pk>/', views.cancel_request, name='cancel_request'),
    path('admin/list/', views.admin_requests, name='admin_list'),
    path('track/<int:pk>/', views.track_request, name='track_request'),
    path('assign_driver/<int:pk>/', views.assign_driver, name='assign_driver'),
    path('mark_completed/<int:pk>/', views.mark_completed, name='mark_completed'),
    path('driver/requests/<int:pk>/', views.driver_request_detail, name='driver_request_detail'),
    path('manage_waste_types/', views.manage_waste_types, name='manage_waste_types'),
    path('reports/download/<str:format>/', views.download_report, name='download_report'),
]
