from django.conf import settings
from django.db import models
from django.utils import timezone

from labour.models import Labour


class Expense(models.Model):
    CATEGORY_CHOICES = [
        ('MACHINE', 'Machine Repairing / Maintenance'),
        ('CHAI', 'Chai / Tea & Snacks'),
        ('FARE', 'Auto / Travel Fare'),
        ('FOOD', 'Food & Meals'),
        ('MATERIAL', 'Material'),
        ('EQUIPMENT', 'Equipment & Tools'),
        ('UTILITIES', 'Utilities'),
        ('OTHER', 'Other'),
    ]
    PAID_VIA_CHOICES = [
        ('CASH', 'Cash'),
        ('UPI', 'UPI'),
        ('BANK', 'Bank Transfer'),
    ]

    labour = models.ForeignKey(
        Labour,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='misc_expenses',
        verbose_name='Labour / Company',
    )
    project = models.ForeignKey(
        'projects.Project',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='expenses',
        verbose_name='Project / Site',
    )
    title = models.CharField(max_length=160, blank=True)
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, default='MACHINE')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    expense_date = models.DateField(default=timezone.localdate, db_index=True)
    paid_via = models.CharField(max_length=10, choices=PAID_VIA_CHOICES, default='CASH')
    notes = models.TextField(blank=True, verbose_name='Remarks / Note')
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='expenses',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-expense_date', '-created_at']

    def __str__(self):
        return f'{self.title} - ₹{self.amount}'


class Challan(models.Model):
    STATUS_RECEIVED = 'RECEIVED'
    STATUS_PENDING = 'PENDING'
    STATUS_PAID = 'PAID'
    STATUS_CHOICES = [
        (STATUS_RECEIVED, 'Received'),
        (STATUS_PENDING, 'Pending'),
        (STATUS_PAID, 'Paid'),
    ]
    MATERIAL_CATEGORIES = [
        ('CEMENT', 'Cement'),
        ('SAND', 'Sand / Aggregate / Metal'),
        ('STEEL', 'Steel / TMT'),
        ('BRICKS', 'Bricks / AAC Blocks'),
        ('TILES', 'Tiles / Marble / Granite'),
        ('ELECTRICAL', 'Electrical'),
        ('PLUMBING', 'Plumbing'),
        ('PAINT', 'Paint / Hardware / Wood'),
        ('OTHER', 'Other'),
    ]
    PAYMENT_MODE_CHOICES = [
        ('CREDIT', 'Credit / Unpaid'),
        ('BANK', 'Bank Transfer'),
        ('UPI', 'UPI'),
        ('CASH', 'Cash'),
        ('CHEQUE', 'Cheque'),
    ]

    challan_number = models.CharField(max_length=60, unique=True, verbose_name='Challan No')
    invoice_no = models.CharField(max_length=60, blank=True, verbose_name='Bill / Invoice No')
    project = models.ForeignKey(
        'projects.Project',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='challans',
        verbose_name='Building / Project',
    )
    wing = models.CharField(max_length=60, blank=True, verbose_name='Wing / Floor')
    order_ref = models.CharField(max_length=80, blank=True, verbose_name='Order Ref / PO')
    challan_date = models.DateField(default=timezone.localdate, db_index=True, verbose_name='Challan Date')
    received_date = models.DateField(null=True, blank=True, verbose_name='Received Date')
    supplier_name = models.CharField(max_length=160, default='', verbose_name='Supplier / Party Name')
    supplier_phone = models.CharField(max_length=20, blank=True, verbose_name='Supplier Phone')
    account_of = models.CharField(max_length=120, blank=True, verbose_name='Account Of')
    vehicle_no = models.CharField(max_length=40, blank=True, verbose_name='Truck / Vehicle No')
    driver_name = models.CharField(max_length=100, blank=True, verbose_name='Driver Name')
    driver_phone = models.CharField(max_length=20, blank=True, verbose_name='Driver Mobile')
    unloaded_by = models.CharField(max_length=100, blank=True, verbose_name='Received / Unloaded By')
    material_category = models.CharField(max_length=20, choices=MATERIAL_CATEGORIES, default='CEMENT', verbose_name='Material Category')
    material_item = models.CharField(max_length=160, default='', verbose_name='Material / Item')
    quantity_unit = models.CharField(max_length=80, blank=True, verbose_name='Quantity / Unit')
    rate_per_unit = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='Rate / Unit (₹)')
    gst_percent = models.DecimalField(max_digits=5, decimal_places=2, default=0, verbose_name='GST %')
    gst_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='GST Amount (₹)')
    transport_charge = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='Transport / Unloading (₹)')
    amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='Total Amount (₹)')
    payment_mode = models.CharField(max_length=10, choices=PAYMENT_MODE_CHOICES, default='CREDIT', verbose_name='Payment Mode')
    paid_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='Paid Amount (₹)')
    paid_date = models.DateField(null=True, blank=True, verbose_name='Paid Date')
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default=STATUS_RECEIVED)
    url_link = models.URLField(blank=True, verbose_name='URL Link')
    remarks = models.TextField(blank=True, verbose_name='Remarks / Note')
    photo = models.ImageField(upload_to='challan_photos/', blank=True, null=True, verbose_name='Photo 1')
    photo2 = models.ImageField(upload_to='challan_photos/', blank=True, null=True, verbose_name='Photo 2')
    photo3 = models.ImageField(upload_to='challan_photos/', blank=True, null=True, verbose_name='Photo 3')
    photo4 = models.ImageField(upload_to='challan_photos/', blank=True, null=True, verbose_name='Photo 4')
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='challans',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-challan_date', '-created_at']

    def __str__(self):
        return f'{self.challan_number} - {self.supplier_name}'

    @property
    def balance_due(self):
        return (self.amount or 0) - (self.paid_amount or 0)


class Advance(models.Model):
    PAID_VIA_CHOICES = [
        ('CASH', 'Cash'),
        ('UPI', 'UPI'),
        ('BANK', 'Bank Transfer'),
    ]

    labour = models.ForeignKey(Labour, on_delete=models.CASCADE, related_name='advances')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    advance_date = models.DateField(default=timezone.localdate, db_index=True)
    paid_via = models.CharField(max_length=10, choices=PAID_VIA_CHOICES, default='CASH')
    reference_number = models.CharField(max_length=100, blank=True)
    notes = models.TextField(blank=True, verbose_name='Note & Remark')
    added_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='added_advances',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-advance_date', '-created_at']

    def __str__(self):
        return f'{self.labour.full_name} - ₹{self.amount} ({self.advance_date})'


class SupervisorPettyCash(models.Model):
    MODE_CHOICES = [
        ('CASH', 'Cash'),
        ('UPI', 'UPI'),
        ('BANK', 'Bank Transfer'),
    ]

    supervisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='petty_cash_entries',
    )
    project = models.ForeignKey(
        'projects.Project',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='petty_cash_entries',
    )
    amount = models.DecimalField(max_digits=10, decimal_places=2, verbose_name='Cash Given (₹)')
    given_date = models.DateField(default=timezone.localdate, db_index=True)
    payment_mode = models.CharField(max_length=10, choices=MODE_CHOICES, default='CASH')
    notes = models.CharField(max_length=255, blank=True, verbose_name='Purpose / Note')
    given_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='issued_petty_cash',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-given_date', '-created_at']

    def __str__(self):
        return f'{self.supervisor.username} - ₹{self.amount} ({self.given_date})'
