from django.urls import path

from . import views

urlpatterns = [
    path('supervisor/attendance/', views.daily_attendance, name='daily_attendance'),
    path('supervisor/attendance/mark/<int:labour_id>/', views.mark_attendance, name='mark_attendance'),
    path('supervisor/attendance/delete/<int:labour_id>/', views.delete_attendance, name='delete_attendance'),
    path('supervisor/attendance/mark-all/', views.mark_all_present, name='mark_all_present'),
    path('supervisor/attendance/scan/', views.scan_attendance, name='scan_attendance'),
    path('supervisor/attendance-sheet/', views.attendance_sheet, name='attendance_sheet'),
    path('supervisor/attendance-sheet/card/<int:labour_id>/', views.workman_attendance_card, name='workman_attendance_card'),
    path('supervisor/attendance-sheet/card-photo/<int:pk>/delete/', views.delete_scanned_card, name='delete_scanned_card'),
]
