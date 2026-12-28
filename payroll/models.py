from django.conf import settings
from django.db import models
from django.utils import timezone

from labour.models import Labour


class WageTransfer(models.Model):
    METHOD_BANK = 'BANK'
    METHOD_UPI = 'UPI'
    METHOD_CHOICES = [
        (METHOD_BANK, 'Bank Transfer'),
        (METHOD_UPI, 'UPI'),
    ]

    STATUS_COMPLETED = 'COMPLETED'
    STATUS_PENDING = 'PENDING'
    STATUS_FAILED = 'FAILED'
    STATUS_CHOICES = [
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_PENDING, 'Pending'),
        (STATUS_FAILED, 'Failed'),
    ]

    labour = models.ForeignKey(Labour, on_delete=models.CASCADE, related_name='transfers')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_method = models.CharField(max_length=10, choices=METHOD_CHOICES, default=METHOD_UPI)
    reference_number = models.CharField(max_length=100, blank=True, help_text='UTR / UPI Transaction ID')
    for_month = models.PositiveSmallIntegerField(db_index=True)
    for_year = models.PositiveIntegerField(db_index=True)
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default=STATUS_COMPLETED, verbose_name='Transfer Status')
    transfer_date = models.DateField(default=timezone.localdate, verbose_name='Transfer Date')
    transferred_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='initiated_transfers',
    )
    transferred_at = models.DateTimeField(auto_now_add=True)
    notes = models.TextField(blank=True, verbose_name='Note & Remark')

    class Meta:
        ordering = ['-transfer_date', '-transferred_at']

    def __str__(self):
        return f'{self.labour.full_name} - ₹{self.amount} ({self.payment_method})'
