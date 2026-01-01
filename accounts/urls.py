from django.urls import path
from . import views

app_name = 'accounts'

urlpatterns = [
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('manage/', views.manage_users, name='manage'),
    path('manage/<int:user_id>/toggle/', views.toggle_active, name='toggle_active'),
    path('manage/<int:user_id>/delete/', views.delete_user, name='delete_user'),
    path('manage/<int:user_id>/set_role/<str:role>/', views.set_role, name='set_role'),
]
