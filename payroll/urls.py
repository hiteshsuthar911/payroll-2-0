from django.urls import path

from . import views

urlpatterns = [
    path('admin-portal/transfers/', views.bank_upi_transfers, name='bank_upi_transfers'),
    path('admin-portal/transfer-history/', views.transfer_history, name='transfer_history'),
    path('admin-portal/transfers/<int:pk>/edit/', views.transfer_edit, name='transfer_edit'),
    path('admin-portal/transfers/<int:pk>/delete/', views.transfer_delete, name='transfer_delete'),
    path('admin-portal/transfers/<int:pk>/receipt/', views.transfer_receipt, name='transfer_receipt'),
    path('supervisor/wage-report/', views.wage_report, name='wage_report'),
    path('monthly-summary/', views.monthly_summary, name='monthly_summary'),
]
