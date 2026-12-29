from django.conf import settings
from django.db import models
from django.utils import timezone


class Labour(models.Model):
    ROLE_MISTRY = 'Mistry'
    ROLE_HELPER = 'Helper'
    LABOUR_TYPE_CHOICES = [
        (ROLE_MISTRY, 'Mistry'),
        (ROLE_HELPER, 'Helper'),
    ]

    WORK_CATEGORY_CHOICES = [
        ('CIVIL', 'Civil / Mason'),
        ('PLUMBER', 'Plumber'),
        ('WOODEN', 'Wooden / Carpenter'),
        ('PAINTER', 'Painter'),
        ('ELECTRICIAN', 'Electrician'),
        ('GYPSUM', 'Gypsum / POP'),
        ('TILING', 'Tiling / Marble'),
        ('WATERPROOFING', 'Waterproofing'),
        ('FABRICATION', 'Fabrication / Welding'),
        ('ALUMINIUM', 'Aluminium / Glass'),
        ('HVAC', 'HVAC / AC'),
        ('INTERIOR', 'Interior Work'),
        ('GENERAL', 'General / Helper'),
        ('OTHER', 'Other'),
    ]

    PREF_BANK = 'BANK'
    PREF_UPI = 'UPI'
    PREFERENCE_CHOICES = [
        (PREF_BANK, 'Bank Transfer'),
        (PREF_UPI, 'UPI'),
    ]

    UPI_APP_CHOICES = [
        ('', '-- Select UPI App --'),
        ('GPAY', 'Google Pay (GPay)'),
        ('PHONEPE', 'PhonePe'),
        ('PAYTM', 'Paytm'),
        ('BHIM', 'BHIM UPI'),
        ('AMAZON', 'Amazon Pay'),
        ('OTHER', 'Other'),
    ]

    full_name = models.CharField(max_length=120, verbose_name='Full Name')
    trade_role = models.CharField(
        max_length=20,
        choices=LABOUR_TYPE_CHOICES,
        default=ROLE_HELPER,
        verbose_name='Labour Type',
    )
    work_category = models.CharField(
        max_length=25,
        choices=WORK_CATEGORY_CHOICES,
        default='CIVIL',
        db_index=True,
        verbose_name='Work Category',
    )
    daily_wage = models.DecimalField(
        max_digits=8,
        decimal_places=2,
        verbose_name='12 Hr Wage (₹)',
    )
    phone = models.CharField(max_length=15, blank=True, verbose_name='Mobile No (+91, Optional)')
    address = models.TextField(blank=True, verbose_name='House / Street / Landmark')
    city = models.CharField(max_length=80, blank=True, verbose_name='City / Village / Town')
    taluka = models.CharField(max_length=80, blank=True, verbose_name='Taluka / Tehsil')
    district = models.CharField(max_length=80, blank=True, verbose_name='District')
    state = models.CharField(max_length=80, blank=True, verbose_name='State / UT')
    pincode = models.CharField(max_length=6, blank=True, verbose_name='PIN Code')
    joining_date = models.DateField(default=timezone.localdate, verbose_name='Joining Date')
    aadhaar_number = models.CharField(max_length=14, blank=True, verbose_name='Aadhaar Card Number')
    photo = models.ImageField(upload_to='labour_photos/', blank=True, null=True, verbose_name='Live Photo')
    is_active = models.BooleanField(default=True)

    payment_preference = models.CharField(max_length=10, choices=PREFERENCE_CHOICES, default=PREF_UPI)
    upi_id = models.CharField(max_length=100, blank=True, verbose_name='UPI ID')
    upi_app = models.CharField(max_length=20, choices=UPI_APP_CHOICES, blank=True, verbose_name='UPI App')

    account_holder_name = models.CharField(max_length=120, blank=True, verbose_name='Account Holder Name')
    account_number = models.CharField(max_length=30, blank=True, verbose_name='Account Number')
    branch_name = models.CharField(max_length=120, blank=True, verbose_name='Branch Name')
    bank_name = models.CharField(max_length=120, blank=True, verbose_name='Bank Name')
    ifsc_code = models.CharField(max_length=11, blank=True, verbose_name='IFSC Code')

    assigned_supervisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='assigned_labours',
        limit_choices_to={'role': 'SUPERVISOR'},
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['full_name']

    def __str__(self):
        return f'{self.full_name} ({self.trade_role})'
