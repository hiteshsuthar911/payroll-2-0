import json
from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.http import HttpResponse, JsonResponse
from django.urls import include, path


def pwa_manifest(request):
    manifest = {
        'name': 'Payroll 2.0 - Workforce & Site ERP',
        'short_name': 'Payroll 2.0',
        'description': 'Construction Workforce, Attendance, Payroll, Challans & Project P&L',
        'start_url': '/',
        'scope': '/',
        'display': 'standalone',
        'orientation': 'portrait-primary',
        'background_color': '#714B67',
        'theme_color': '#714B67',
        'icons': [
            {'src': '/static/icons/icon-192.png', 'sizes': '192x192', 'type': 'image/png', 'purpose': 'any maskable'},
            {'src': '/static/icons/icon-512.png', 'sizes': '512x512', 'type': 'image/png', 'purpose': 'any maskable'},
        ],
    }
    return HttpResponse(json.dumps(manifest), content_type='application/manifest+json')


def pwa_sw(request):
    js = """
const CACHE_NAME = 'payroll-2-0-v1';
self.addEventListener('install', (e) => { self.skipWaiting(); });
self.addEventListener('activate', (e) => { e.waitUntil(self.clients.claim()); });
self.addEventListener('fetch', (e) => {
  if (e.request.method !== 'GET') return;
  e.respondWith(fetch(e.request).catch(() => caches.match(e.request)));
});
"""
    resp = HttpResponse(js.strip(), content_type='application/javascript')
    resp['Service-Worker-Allowed'] = '/'
    return resp


urlpatterns = [
    path('healthz/', lambda request: HttpResponse('ok', content_type='text/plain'), name='healthz'),
    path('manifest.webmanifest', pwa_manifest, name='pwa_manifest'),
    path('sw.js', pwa_sw, name='pwa_sw'),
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
