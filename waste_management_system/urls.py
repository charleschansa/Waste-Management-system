from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import path, include
from accounts import views as account_views
from waste import views as waste_views

urlpatterns = [
    path('admin/', admin.site.urls),
    path('accounts/', include(('accounts.urls', 'accounts'), namespace='accounts')),
    path('', account_views.login_view, name='landing'),
    path('dashboard/', include(('dashboard.urls', 'dashboard'), namespace='dashboard')),
    path('waste/', include(('waste.urls', 'waste'), namespace='waste')),
    path('reports/', waste_views.generate_report, name='reports'),
    path('reports/download/<str:format>/', waste_views.download_report, name='reports_download'),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
