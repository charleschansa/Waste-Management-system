from django.urls import path
from . import views

app_name = 'dashboard'

urlpatterns = [
    path('', views.home, name='home'),
    path('admin/', views.admin_home, name='admin_home'),
    path('driver/', views.driver_home, name='driver_home'),
]
