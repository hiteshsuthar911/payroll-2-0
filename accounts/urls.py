from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path('', views.home_portal, name='home'),
    path('portal-redirect/', views.portal_redirect, name='portal_redirect'),
    path('apps/', views.odoo_apps, name='odoo_apps'),
    path('profile/', views.my_profile, name='my_profile'),
    path('login/', views.PortalLoginView.as_view(), name='login'),
    path('logout/', LogoutView.as_view(), name='logout'),
    path('forgot-password/', views.forgot_password_request, name='forgot_password'),
    path('change-password/', views.force_password_change, name='force_password_change'),
    path('password-reset/<int:pk>/approve/', views.approve_password_reset, name='approve_password_reset'),
    path('password-reset/<int:pk>/reject/', views.reject_password_reset, name='reject_password_reset'),
    path('admin-portal/dashboard/', views.admin_dashboard, name='admin_dashboard'),
    path('admin-portal/supervisors/', views.supervisor_list, name='supervisor_list'),
    path('admin-portal/supervisors/<int:pk>/toggle/', views.supervisor_toggle_active, name='supervisor_toggle_active'),
    path('admin-portal/supervisors/<int:pk>/edit/', views.supervisor_edit, name='supervisor_edit'),
    path('admin-portal/supervisors/<int:pk>/delete/', views.supervisor_delete, name='supervisor_delete'),
    path('superadmin-portal/admins/', views.admin_list, name='admin_list'),
    path('superadmin-portal/admins/<int:pk>/toggle/', views.admin_toggle_active, name='admin_toggle_active'),
    path('superadmin-portal/admins/<int:pk>/edit/', views.admin_edit, name='admin_edit'),
    path('superadmin-portal/admins/<int:pk>/delete/', views.admin_delete, name='admin_delete'),
    path('admin-portal/month-locks/', views.month_lock_list, name='month_lock_list'),
    path('admin-portal/month-locks/toggle/', views.toggle_month_lock, name='toggle_month_lock'),
    path('admin-portal/audit-log/', views.audit_log_list, name='audit_log_list'),
    path('supervisor/dashboard/', views.supervisor_dashboard, name='supervisor_dashboard'),
    path('search/', views.global_search, name='global_search'),
    path('api/india-location/', views.india_location_lookup, name='india_location_lookup'),
    path('api/form-suggestions/', views.form_suggestions_api, name='form_suggestions_api'),
]
