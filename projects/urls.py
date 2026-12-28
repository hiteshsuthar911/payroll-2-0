from django.urls import path
from . import views

urlpatterns = [
    path('admin-portal/projects/', views.project_list, name='project_list'),
    path('admin-portal/projects/<int:pk>/edit/', views.project_edit, name='project_edit'),
    path('admin-portal/projects/<int:pk>/delete/', views.project_delete, name='project_delete'),
    path('admin-portal/projects/pnl/', views.project_pnl, name='project_pnl'),
    path('admin-portal/client-payments/', views.client_payment_list, name='client_payment_list'),
    path('admin-portal/client-payments/<int:pk>/edit/', views.client_payment_edit, name='client_payment_edit'),
    path('admin-portal/client-payments/<int:pk>/delete/', views.client_payment_delete, name='client_payment_delete'),
    path('work-progress/', views.work_progress_list, name='work_progress_list'),
    path('work-progress/<int:pk>/edit/', views.work_progress_edit, name='work_progress_edit'),
    path('work-progress/<int:pk>/delete/', views.work_progress_delete, name='work_progress_delete'),
    path('projects/plans/', views.project_plan_list, name='project_plan_list'),
    path('projects/plans/<int:pk>/delete/', views.project_plan_delete, name='project_plan_delete'),
]
