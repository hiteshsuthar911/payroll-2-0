from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import HttpResponse
from django.urls import include, path

urlpatterns = [
    path('healthz/', lambda request: HttpResponse('ok', content_type='text/plain'), name='healthz'),
    path('django-admin/', admin.site.urls),
    path('', include('accounts.urls')),
    path('', include('labour.urls')),
    path('', include('attendance.urls')),
    path('', include('payroll.urls')),
    path('', include('finance.urls')),
    path('', include('projects.urls')),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
