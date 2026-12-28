from decimal import Decimal
from django.conf import settings
from django.db import models

from labour.models import Labour


class Attendance(models.Model):
    STATUS_PRESENT = 'PRESENT'
    STATUS_HALF = 'HALF'
    STATUS_ONE_HALF = 'ONE_HALF'
    STATUS_ABSENT = 'ABSENT'
    STATUS_CHOICES = [
        (STATUS_PRESENT, 'Full Day (8 hrs)'),
        (STATUS_HALF, 'Half Day (4 hrs)'),
        (STATUS_ONE_HALF, '1.5 Day (12 hrs)'),
        (STATUS_ABSENT, 'Absent (0 hrs)'),
    ]

    labour = models.ForeignKey(Labour, on_delete=models.CASCADE, related_name='attendances')
    project = models.ForeignKey(
        'projects.Project',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='attendances',
    )
    date = models.DateField(db_index=True)
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default=STATUS_PRESENT)
    overtime_hours = models.DecimalField(max_digits=4, decimal_places=1, default=Decimal('0.0'))
    marked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='marked_attendances',
    )
    remarks = models.CharField(max_length=200, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('labour', 'date')
        ordering = ['-date', 'labour__full_name']

    def __str__(self):
        return f'{self.labour.full_name} - {self.date} ({self.status})'

    @property
    def day_weight(self):
        if self.status == self.STATUS_PRESENT:
            return Decimal('1.0')
        if self.status == self.STATUS_HALF:
            return Decimal('0.5')
        if self.status == self.STATUS_ONE_HALF:
            return Decimal('1.5')
        return Decimal('0.0')

    @property
    def shift_hours(self):
        if self.status == self.STATUS_PRESENT:
            return Decimal('8.0')
        if self.status == self.STATUS_HALF:
            return Decimal('4.0')
        if self.status == self.STATUS_ONE_HALF:
            return Decimal('12.0')
        return Decimal('0.0')

    @property
    def total_hours(self):
        return self.shift_hours + (self.overtime_hours or Decimal('0.0'))

    @property
    def wage_earned(self):
        hourly_rate = self.labour.daily_wage / Decimal('12')
        return (self.total_hours * hourly_rate).quantize(Decimal('0.01'))


class ScannedAttendanceCard(models.Model):
    labour = models.ForeignKey(Labour, on_delete=models.CASCADE, related_name='scanned_cards')
    month = models.PositiveSmallIntegerField()
    year = models.PositiveIntegerField()
    card_photo = models.ImageField(upload_to='scanned_cards/')
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='uploaded_attendance_cards',
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-uploaded_at']

    def __str__(self):
        return f'{self.labour.full_name} - {self.month}/{self.year}'
