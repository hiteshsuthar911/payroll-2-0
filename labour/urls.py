from django.urls import path

from . import views

urlpatterns = [
    path('admin-portal/labour/', views.labour_list, name='labour_list'),
    path('admin-portal/labour/add/', views.labour_create, name='labour_create'),
    path('admin-portal/labour/<int:pk>/edit/', views.labour_edit, name='labour_edit'),
    path('admin-portal/labour/<int:pk>/toggle/', views.labour_toggle_active, name='labour_toggle_active'),
    path('admin-portal/labour/<int:pk>/delete/', views.labour_delete, name='labour_delete'),
    path('admin-portal/labour/<int:pk>/id-card/', views.labour_id_card, name='labour_id_card'),
    path('admin-portal/labour/<int:pk>/profile/', views.labour_profile, name='labour_profile'),
    path('admin-portal/labour-cards/', views.labour_cards, name='labour_cards'),
    path('admin-portal/labour/attendance-cards/', views.admin_attendance_cards, name='admin_attendance_cards'),
    path('admin-portal/labour/attendance-cards/<int:pk>/', views.admin_workman_card_view, name='admin_workman_card_view'),
]
