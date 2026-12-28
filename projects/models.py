from django.conf import settings
from django.db import models
from django.utils import timezone


class Project(models.Model):
    TYPE_RESIDENTIAL = 'RESIDENTIAL'
    TYPE_COMMERCIAL = 'COMMERCIAL'
    TYPE_FLAT_INTERIOR = 'FLAT_INTERIOR'
    TYPE_CIVIL = 'CIVIL'
    TYPE_CHOICES = [
        (TYPE_RESIDENTIAL, 'Residential Building'),
        (TYPE_COMMERCIAL, 'Commercial Building'),
        (TYPE_FLAT_INTERIOR, 'Flat Interior'),
        (TYPE_CIVIL, 'Only Civil Work'),
    ]

    STATUS_ACTIVE = 'ACTIVE'
    STATUS_COMPLETED = 'COMPLETED'
    STATUS_ON_HOLD = 'ON_HOLD'
    STATUS_CHOICES = [
        (STATUS_ACTIVE, 'Active'),
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_ON_HOLD, 'On Hold'),
    ]

    name = models.CharField(max_length=160, verbose_name='Project / Site Name')
    project_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default=TYPE_RESIDENTIAL, verbose_name='Project Type')
    client_name = models.CharField(max_length=140, blank=True, verbose_name='Client Name')
    client_phone = models.CharField(max_length=20, blank=True, verbose_name='Client Phone')
    location = models.CharField(max_length=200, blank=True, verbose_name='Site Location')
    contract_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0, verbose_name='Contract / Quoted Value (₹)')
    start_date = models.DateField(default=timezone.localdate, verbose_name='Start Date')
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default=STATUS_ACTIVE)
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at', 'name']

    def __str__(self):
        return f'{self.name} ({self.get_project_type_display()})'


class ClientPayment(models.Model):
    MODE_CHOICES = [
        ('BANK', 'Bank Transfer'),
        ('UPI', 'UPI'),
        ('CASH', 'Cash'),
        ('CHEQUE', 'Cheque'),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='client_payments')
    amount = models.DecimalField(max_digits=12, decimal_places=2, verbose_name='Amount Received (₹)')
    payment_date = models.DateField(default=timezone.localdate, verbose_name='Payment Date')
    payment_mode = models.CharField(max_length=10, choices=MODE_CHOICES, default='BANK', verbose_name='Payment Mode')
    reference_number = models.CharField(max_length=100, blank=True, verbose_name='Reference / Cheque No')
    notes = models.TextField(blank=True, verbose_name='Note / Milestone')
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='received_client_payments',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-payment_date', '-created_at']

    def __str__(self):
        return f'{self.project.name} - ₹{self.amount}'


class WorkProgress(models.Model):
    STATUS_ONGOING = 'ONGOING'
    STATUS_COMPLETED = 'COMPLETED'
    STATUS_PENDING = 'PENDING'
    STATUS_CHOICES = [
        (STATUS_ONGOING, 'Ongoing'),
        (STATUS_COMPLETED, 'Completed'),
        (STATUS_PENDING, 'Pending'),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='work_progresses', verbose_name='Building / Project')
    task_category = models.CharField(max_length=60, default='Site', blank=True, verbose_name='Task Category')
    task_name = models.CharField(max_length=120, default='', verbose_name='Task Name')
    step_name = models.CharField(max_length=160, blank=True, verbose_name='Step Name')
    task_details = models.TextField(blank=True, verbose_name='Task Details')
    wing = models.CharField(max_length=60, blank=True, verbose_name='Wing')
    floor = models.CharField(max_length=30, blank=True, verbose_name='Floor')
    flat_or_unit = models.CharField(max_length=60, blank=True, verbose_name='Flat / Unit')
    location = models.CharField(max_length=100, blank=True, verbose_name='Location')
    skilled_workers = models.PositiveSmallIntegerField(default=0, verbose_name='Skilled')
    unskilled_workers = models.PositiveSmallIntegerField(default=0, verbose_name='Unskilled')
    cement_bags = models.PositiveSmallIntegerField(default=0, verbose_name='Cement Used (Bags)')
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default=STATUS_ONGOING)
    url_link = models.URLField(blank=True, verbose_name='URL Link')
    work_date = models.DateField(default=timezone.localdate, verbose_name='Entry Date')
    completed_date = models.DateField(null=True, blank=True, verbose_name='Completed Date')
    completion_percent = models.PositiveSmallIntegerField(default=0, verbose_name='Completion %')
    file1 = models.ImageField(upload_to='work_progress/', blank=True, null=True, verbose_name='Photo 1')
    file2 = models.ImageField(upload_to='work_progress/', blank=True, null=True, verbose_name='Photo 2')
    file3 = models.ImageField(upload_to='work_progress/', blank=True, null=True, verbose_name='Photo 3')
    file4 = models.ImageField(upload_to='work_progress/', blank=True, null=True, verbose_name='Photo 4')
    logged_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='logged_work_progress',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-work_date', '-created_at']

    def __str__(self):
        return f'{self.project.name} - {self.task_name}'


class ProjectPlan(models.Model):
    PLAN_TYPE_CHOICES = [
        ('ARCHITECTURAL', 'Architectural'),
        ('STRUCTURAL', 'Structural'),
        ('ELECTRICAL', 'Electrical'),
        ('PLUMBING', 'Plumbing'),
        ('INTERIOR', 'Interior'),
        ('FLOOR_PLAN', 'Floor Plan'),
        ('OTHER', 'Other'),
    ]

    project = models.ForeignKey(Project, on_delete=models.CASCADE, related_name='plans', verbose_name='Building / Project')
    plan_type = models.CharField(max_length=20, choices=PLAN_TYPE_CHOICES, default='FLOOR_PLAN', verbose_name='Plan Type')
    title = models.CharField(max_length=160, verbose_name='Plan Title')
    wing_floor = models.CharField(max_length=80, blank=True, verbose_name='Wing / Floor')
    plan_file = models.FileField(upload_to='project_plans/', verbose_name='Plan File (PDF / Image)')
    notes = models.TextField(blank=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='uploaded_plans',
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-uploaded_at']

    def __str__(self):
        return f'{self.project.name} - {self.title}'
