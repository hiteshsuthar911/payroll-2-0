from django.urls import path

from . import views

urlpatterns = [
    path('admin-portal/expenses/', views.expense_list, name='expense_list'),
    path('admin-portal/expenses/<int:pk>/edit/', views.expense_edit, name='expense_edit'),
    path('admin-portal/expenses/<int:pk>/delete/', views.expense_delete, name='expense_delete'),
    path('admin-portal/challans/', views.challan_list, name='challan_list'),
    path('admin-portal/challans/<int:pk>/edit/', views.challan_edit, name='challan_edit'),
    path('admin-portal/challans/<int:pk>/delete/', views.challan_delete, name='challan_delete'),
    path('admin-portal/challans/<int:pk>/mark-paid/', views.challan_mark_paid, name='challan_mark_paid'),
    path('admin-portal/challans/<int:pk>/print/', views.challan_print, name='challan_print'),
    path('admin-portal/advances/record/', views.advance_record, name='advance_record'),
    path('admin-portal/advances/by-labour/', views.advance_by_labour, name='advance_by_labour'),
    path('admin-portal/advances/<int:pk>/edit/', views.advance_edit, name='advance_edit'),
    path('admin-portal/advances/<int:pk>/delete/', views.advance_delete, name='advance_delete'),
    path('admin-portal/petty-cash/', views.petty_cash_list, name='petty_cash_list'),
    path('admin-portal/petty-cash/<int:pk>/delete/', views.petty_cash_delete, name='petty_cash_delete'),
    path('admin-portal/material-stock/', views.material_stock, name='material_stock'),
]
