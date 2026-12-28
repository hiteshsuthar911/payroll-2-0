import re
from django import forms
from accounts.india_data import INDIAN_STATES
from accounts.models import User
from .models import Labour


class LabourForm(forms.ModelForm):
    class Meta:
        model = Labour
        fields = (
            'full_name',
            'trade_role',
            'daily_wage',
            'phone',
            'joining_date',
            'aadhaar_number',
            'address',
            'city',
            'taluka',
            'district',
            'state',
            'pincode',
            'photo',
            'assigned_supervisor',
            'payment_preference',
            'upi_id',
            'upi_app',
            'account_holder_name',
            'account_number',
            'bank_name',
            'branch_name',
            'ifsc_code',
            'is_active',
        )
        widgets = {
            'full_name': forms.TextInput(attrs={'placeholder': 'e.g. Ramesh Kumar', 'class': 'text-capitalize'}),
            'daily_wage': forms.NumberInput(attrs={'placeholder': 'e.g. 800', 'step': '0.01', 'min': '0'}),
            'phone': forms.TextInput(attrs={'placeholder': '+91 9876543210', 'maxlength': '14', 'inputmode': 'tel'}),
            'joining_date': forms.DateInput(attrs={'type': 'date'}),
            'aadhaar_number': forms.TextInput(attrs={'placeholder': 'XXXX XXXX XXXX', 'maxlength': '14', 'inputmode': 'numeric'}),
            'address': forms.Textarea(attrs={'rows': 2, 'placeholder': 'House / Chawl / Street / Landmark'}),
            'city': forms.TextInput(attrs={'placeholder': 'Village / Town / City', 'class': 'text-capitalize'}),
            'taluka': forms.TextInput(attrs={'placeholder': 'Taluka / Tehsil / Block', 'class': 'text-capitalize'}),
            'district': forms.TextInput(attrs={'placeholder': 'Select or type District', 'list': 'districtSuggestions', 'class': 'text-capitalize'}),
            'state': forms.Select(choices=INDIAN_STATES),
            'pincode': forms.TextInput(attrs={'placeholder': '6-digit PIN (auto-fills)', 'maxlength': '6', 'inputmode': 'numeric'}),
            'photo': forms.ClearableFileInput(attrs={'accept': 'image/*', 'capture': 'user'}),
            'upi_id': forms.TextInput(attrs={'placeholder': 'name@okaxis (lowercase)', 'class': 'text-lowercase'}),
            'account_holder_name': forms.TextInput(attrs={'placeholder': 'AS ON BANK PASSBOOK (CAPITAL)', 'class': 'text-uppercase'}),
            'account_number': forms.TextInput(attrs={'placeholder': 'Digits only (9-18 digits)', 'inputmode': 'numeric', 'maxlength': '18'}),
            'bank_name': forms.TextInput(attrs={'placeholder': 'e.g. STATE BANK OF INDIA (CAPITAL)', 'class': 'text-uppercase'}),
            'branch_name': forms.TextInput(attrs={'placeholder': 'e.g. Andheri West', 'class': 'text-capitalize'}),
            'ifsc_code': forms.TextInput(attrs={'placeholder': 'e.g. SBIN0001234 (11 CAPS)', 'maxlength': '11', 'class': 'text-uppercase'}),
        }
        help_texts = {
            'full_name': 'Title Case (auto-formatted).',
            'phone': 'Indian mobile format: +91 followed by 10 digits (e.g. +91 9876543210).',
            'aadhaar_number': '12-digit Aadhaar formatted as XXXX XXXX XXXX.',
            'upi_id': 'Must be lowercase (e.g. ramesh@okicici).',
            'account_holder_name': 'Automatically saved in CAPITAL letters.',
            'bank_name': 'Automatically saved in CAPITAL letters.',
            'branch_name': 'Title Case (e.g. Surat Main).',
            'ifsc_code': '11 characters in CAPITAL: 4 letters + 0 + 6 alphanumeric (e.g. SBIN0001234).',
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_supervisor'].queryset = User.objects.filter(
            role=User.ROLE_SUPERVISOR, is_active=True
        )
        self.fields['assigned_supervisor'].required = False

    def clean_full_name(self):
        return ' '.join(self.cleaned_data['full_name'].split()).title()

    def clean_phone(self):
        raw = re.sub(r'[\s\-()]', '', self.cleaned_data['phone'])
        if raw.startswith('+91'):
            digits = raw[3:]
        elif raw.startswith('91') and len(raw) == 12:
            digits = raw[2:]
        elif raw.startswith('0') and len(raw) == 11:
            digits = raw[1:]
        else:
            digits = raw

        if not re.fullmatch(r'[6-9]\d{9}', digits):
            raise forms.ValidationError('Enter a valid 10-digit Indian mobile number (starts with 6-9), e.g. +91 9876543210.')
        return f'+91 {digits}'

    def clean_aadhaar_number(self):
        raw = re.sub(r'\s+', '', self.cleaned_data.get('aadhaar_number', ''))
        if not raw:
            return ''
        if not re.fullmatch(r'\d{12}', raw):
            raise forms.ValidationError('Aadhaar Card Number must be exactly 12 digits (XXXX XXXX XXXX).')
        return f'{raw[0:4]} {raw[4:8]} {raw[8:12]}'

    def clean_upi_id(self):
        upi = self.cleaned_data.get('upi_id', '').strip().lower()
        if upi and not re.fullmatch(r'[a-z0-9.\-_]{2,}@[a-z0-9]{2,}', upi):
            raise forms.ValidationError('Enter a valid lowercase UPI ID (e.g. name@okaxis).')
        return upi

    def clean_account_holder_name(self):
        return ' '.join(self.cleaned_data.get('account_holder_name', '').split()).upper()

    def clean_bank_name(self):
        return ' '.join(self.cleaned_data.get('bank_name', '').split()).upper()

    def clean_branch_name(self):
        return ' '.join(self.cleaned_data.get('branch_name', '').split()).title()

    def clean_account_number(self):
        acc = re.sub(r'\s+', '', self.cleaned_data.get('account_number', ''))
        if acc and not re.fullmatch(r'\d{9,18}', acc):
            raise forms.ValidationError('Account Number must be 9 to 18 digits.')
        return acc

    def clean_ifsc_code(self):
        ifsc = self.cleaned_data.get('ifsc_code', '').strip().upper()
        if ifsc and not re.fullmatch(r'[A-Z]{4}0[A-Z0-9]{6}', ifsc):
            raise forms.ValidationError('IFSC Code must be 11 characters: 4 letters + 0 + 6 alphanumeric (e.g. SBIN0001234).')
        return ifsc

    def clean_city(self):
        return ' '.join(self.cleaned_data.get('city', '').split()).title()

    def clean_taluka(self):
        return ' '.join(self.cleaned_data.get('taluka', '').split()).title()

    def clean_district(self):
        return ' '.join(self.cleaned_data.get('district', '').split()).title()

    def clean_state(self):
        return ' '.join(self.cleaned_data.get('state', '').split()).title()

    def clean_pincode(self):
        pin = re.sub(r'\D', '', self.cleaned_data.get('pincode', ''))
        if pin and not re.fullmatch(r'\d{6}', pin):
            raise forms.ValidationError('PIN Code must be 6 digits.')
        return pin
