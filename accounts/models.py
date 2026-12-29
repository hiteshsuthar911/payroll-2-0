import secrets
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.utils import timezone


def generate_temp_password():
    """Generate a strong, readable 10-char temporary password."""
    upper = 'ABCDEFGHJKLMNPQRSTUVWXYZ'
    lower = 'abcdefghjkmnpqrstuvwxyz'
    digits = '23456789'
    chars = (
        [secrets.choice(upper) for _ in range(3)]
        + [secrets.choice(lower) for _ in range(3)]
        + [secrets.choice(digits) for _ in range(3)]
        + ['@']
    )
    secrets.SystemRandom().shuffle(chars)
    return ''.join(chars)


class User(AbstractUser):
    ROLE_SUPERADMIN = 'SUPERADMIN'
    ROLE_ADMIN = 'ADMIN'
    ROLE_SUPERVISOR = 'SUPERVISOR'
    ROLE_CHOICES = [
        (ROLE_SUPERADMIN, 'Superadmin'),
        (ROLE_ADMIN, 'Admin'),
        (ROLE_SUPERVISOR, 'Supervisor'),
    ]

    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default=ROLE_SUPERVISOR)
    employee_code = models.CharField(max_length=30, blank=True, verbose_name='Supervisor ID / Code')
    phone = models.CharField(max_length=20, blank=True, verbose_name='Mobile No (+91)')
    alternate_phone = models.CharField(max_length=20, blank=True, verbose_name='Alternate Phone')
    aadhaar_number = models.CharField(max_length=14, blank=True, verbose_name='Aadhaar Card Number')
    site_name = models.CharField(max_length=120, blank=True, help_text='Assigned site or department')
    assigned_project = models.ForeignKey(
        'projects.Project',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='supervisors',
        verbose_name='Assigned Project / Site',
    )
    address = models.TextField(blank=True, verbose_name='House / Street / Landmark')
    city = models.CharField(max_length=80, blank=True, verbose_name='City / Village / Town')
    taluka = models.CharField(max_length=80, blank=True, verbose_name='Taluka / Tehsil')
    district = models.CharField(max_length=80, blank=True, verbose_name='District')
    state = models.CharField(max_length=80, blank=True, verbose_name='State / UT')
    pincode = models.CharField(max_length=6, blank=True, verbose_name='PIN Code')
    joining_date = models.DateField(default=timezone.localdate, null=True, blank=True)
    monthly_salary = models.DecimalField(max_digits=10, decimal_places=2, default=0, verbose_name='Monthly Salary (₹)')
    photo = models.ImageField(upload_to='supervisor_photos/', blank=True, null=True)

    # Specific Admin module permissions (Superadmin controls these per Admin)
    can_manage_labour = models.BooleanField(default=True, verbose_name='Labour & Cards')
    can_manage_payroll = models.BooleanField(default=True, verbose_name='Payroll & Transfers')
    can_manage_finance = models.BooleanField(default=True, verbose_name='Advances, Expenses & Challans')
    can_manage_projects = models.BooleanField(default=True, verbose_name='Projects, P&L & Work Progress')
    can_manage_supervisors = models.BooleanField(default=True, verbose_name='Manage Supervisors')
    must_change_password = models.BooleanField(default=False)

    def save(self, *args, **kwargs):
        if self.is_superuser:
            self.role = self.ROLE_SUPERADMIN
        super().save(*args, **kwargs)

    @property
    def is_superadmin_role(self):
        return self.role == self.ROLE_SUPERADMIN or self.is_superuser

    @property
    def is_admin_role(self):
        return self.role in (self.ROLE_ADMIN, self.ROLE_SUPERADMIN) or self.is_superuser

    @property
    def is_supervisor_role(self):
        return self.role == self.ROLE_SUPERVISOR and not self.is_superuser


class PasswordResetRequest(models.Model):
    STATUS_PENDING = 'PENDING'
    STATUS_APPROVED = 'APPROVED'
    STATUS_REJECTED = 'REJECTED'
    STATUS_CHOICES = [
        (STATUS_PENDING, 'Pending'),
        (STATUS_APPROVED, 'Approved'),
        (STATUS_REJECTED, 'Rejected'),
    ]

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='password_reset_requests')
    note = models.CharField(max_length=255, blank=True, verbose_name='Reason / Note')
    status = models.CharField(max_length=15, choices=STATUS_CHOICES, default=STATUS_PENDING)
    generated_password = models.CharField(max_length=40, blank=True)
    requested_at = models.DateTimeField(auto_now_add=True)
    handled_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='handled_password_resets'
    )
    handled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ['-requested_at']

    def __str__(self):
        return f'{self.user.username} ({self.status})'


class MonthLock(models.Model):
    month = models.PositiveSmallIntegerField()
    year = models.PositiveIntegerField()
    is_locked = models.BooleanField(default=True)
    note = models.CharField(max_length=200, blank=True)
    locked_by = models.ForeignKey(
        User, null=True, blank=True, on_delete=models.SET_NULL, related_name='locked_months'
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        unique_together = ('month', 'year')
        ordering = ['-year', '-month']

    def __str__(self):
        return f'{self.month:02d}/{self.year} ({"Locked" if self.is_locked else "Open"})'


def is_month_locked(month: int, year: int) -> bool:
    return MonthLock.objects.filter(month=month, year=year, is_locked=True).exists()


class ActivityLog(models.Model):
    user = models.ForeignKey(User, null=True, blank=True, on_delete=models.SET_NULL, related_name='activity_logs')
    action = models.CharField(max_length=40, db_index=True)
    module = models.CharField(max_length=60, db_index=True)
    object_repr = models.CharField(max_length=200)
    details = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.action} {self.module}: {self.object_repr}'


def log_activity(user, action: str, module: str, object_repr: str, details: str = ''):
    try:
        ActivityLog.objects.create(
            user=user if (user and getattr(user, 'is_authenticated', False)) else None,
            action=action[:40],
            module=module[:60],
            object_repr=str(object_repr)[:200],
            details=details[:500],
        )
    except Exception:
        pass
