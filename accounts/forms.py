import re
from django import forms
from django.contrib.auth.forms import SetPasswordForm

from projects.models import Project
from .india_data import INDIAN_STATES
from .models import User, generate_temp_password


class _SupervisorCleanMixin:
    def clean_first_name(self):
        return ' '.join(self.cleaned_data['first_name'].split()).title()

    def clean_last_name(self):
        return ' '.join(self.cleaned_data.get('last_name', '').split()).title()

    def clean_phone(self):
        raw = re.sub(r'[\s\-()]', '', self.cleaned_data.get('phone', ''))
        if not raw:
            return ''
        if raw.startswith('+91'):
            digits = raw[3:]
        elif raw.startswith('91') and len(raw) == 12:
            digits = raw[2:]
        elif raw.startswith('0') and len(raw) == 11:
            digits = raw[1:]
        else:
            digits = raw
        if not re.fullmatch(r'[6-9]\d{9}', digits):
            raise forms.ValidationError('Enter a valid 10-digit Indian mobile number, e.g. +91 9876543210.')
        return f'+91 {digits}'

    def clean_aadhaar_number(self):
        raw = re.sub(r'\s+', '', self.cleaned_data.get('aadhaar_number', ''))
        if not raw:
            return ''
        if not re.fullmatch(r'\d{12}', raw):
            raise forms.ValidationError('Aadhaar Card Number must be 12 digits (XXXX XXXX XXXX).')
        return f'{raw[0:4]} {raw[4:8]} {raw[8:12]}'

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


class SupervisorCreationForm(_SupervisorCleanMixin, forms.ModelForm):
    first_name = forms.CharField(max_length=80, required=True, label='First Name')
    last_name = forms.CharField(max_length=80, required=False, label='Last Name')
    email = forms.EmailField(required=False)

    class Meta:
        model = User
        fields = (
            'username',
            'first_name',
            'last_name',
            'employee_code',
            'phone',
            'alternate_phone',
            'email',
            'aadhaar_number',
            'assigned_project',
            'site_name',
            'joining_date',
            'monthly_salary',
            'address',
            'city',
            'taluka',
            'district',
            'state',
            'pincode',
            'photo',
        )
        widgets = {
            'employee_code': forms.TextInput(attrs={'placeholder': 'e.g. SUP-001', 'class': 'text-uppercase'}),
            'phone': forms.TextInput(attrs={'placeholder': '+91 9876543210', 'maxlength': '14', 'inputmode': 'tel'}),
            'alternate_phone': forms.TextInput(attrs={'placeholder': 'Optional emergency number'}),
            'aadhaar_number': forms.TextInput(attrs={'placeholder': 'XXXX XXXX XXXX', 'maxlength': '14', 'inputmode': 'numeric'}),
            'site_name': forms.TextInput(attrs={'placeholder': 'e.g. Wing A / Civil Dept'}),
            'joining_date': forms.DateInput(attrs={'type': 'date'}),
            'monthly_salary': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'e.g. 25000'}),
            'address': forms.Textarea(attrs={'rows': 2, 'placeholder': 'House / Street / Landmark...'}),
            'city': forms.TextInput(attrs={'placeholder': 'Village / Town / City', 'class': 'text-capitalize'}),
            'taluka': forms.TextInput(attrs={'placeholder': 'Taluka / Tehsil / Block', 'class': 'text-capitalize'}),
            'district': forms.TextInput(attrs={'placeholder': 'Select or type District', 'list': 'districtSuggestions', 'class': 'text-capitalize'}),
            'state': forms.Select(choices=INDIAN_STATES),
            'pincode': forms.TextInput(attrs={'placeholder': '6-digit PIN (auto-fills)', 'maxlength': '6', 'inputmode': 'numeric'}),
            'photo': forms.ClearableFileInput(attrs={'accept': 'image/*', 'capture': 'user'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_project'].queryset = Project.objects.all()
        self.fields['assigned_project'].required = False
        self.fields['assigned_project'].empty_label = '-- Select Project / Site --'


class AdminCreationForm(_SupervisorCleanMixin, forms.ModelForm):
    first_name = forms.CharField(max_length=80, required=True, label='First Name')
    last_name = forms.CharField(max_length=80, required=False, label='Last Name')
    email = forms.EmailField(required=False)

    class Meta:
        model = User
        fields = (
            'username',
            'first_name',
            'last_name',
            'employee_code',
            'phone',
            'alternate_phone',
            'email',
            'aadhaar_number',
            'assigned_project',
            'site_name',
            'joining_date',
            'monthly_salary',
            'address',
            'city',
            'taluka',
            'district',
            'state',
            'pincode',
            'photo',
            'can_manage_labour',
            'can_manage_payroll',
            'can_manage_finance',
            'can_manage_projects',
            'can_manage_supervisors',
        )
        labels = {
            'employee_code': 'Admin ID / Code',
            'site_name': 'Department / Designation',
        }
        widgets = {
            'employee_code': forms.TextInput(attrs={'placeholder': 'e.g. ADM-001', 'class': 'text-uppercase'}),
            'phone': forms.TextInput(attrs={'placeholder': '+91 9876543210', 'maxlength': '14', 'inputmode': 'tel'}),
            'alternate_phone': forms.TextInput(attrs={'placeholder': 'Optional emergency number'}),
            'aadhaar_number': forms.TextInput(attrs={'placeholder': 'XXXX XXXX XXXX', 'maxlength': '14', 'inputmode': 'numeric'}),
            'site_name': forms.TextInput(attrs={'placeholder': 'e.g. Accounts Admin / Site Admin / HR Admin'}),
            'joining_date': forms.DateInput(attrs={'type': 'date'}),
            'monthly_salary': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'e.g. 40000'}),
            'address': forms.Textarea(attrs={'rows': 2, 'placeholder': 'House / Street / Landmark...'}),
            'city': forms.TextInput(attrs={'placeholder': 'Village / Town / City', 'class': 'text-capitalize'}),
            'taluka': forms.TextInput(attrs={'placeholder': 'Taluka / Tehsil / Block', 'class': 'text-capitalize'}),
            'district': forms.TextInput(attrs={'placeholder': 'Select or type District', 'list': 'districtSuggestions', 'class': 'text-capitalize'}),
            'state': forms.Select(choices=INDIAN_STATES),
            'pincode': forms.TextInput(attrs={'placeholder': '6-digit PIN (auto-fills)', 'maxlength': '6', 'inputmode': 'numeric'}),
            'photo': forms.ClearableFileInput(attrs={'accept': 'image/*', 'capture': 'user'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_project'].queryset = Project.objects.all()
        self.fields['assigned_project'].required = False
        self.fields['assigned_project'].empty_label = '-- All Projects / General --'
        self.fields['monthly_salary'].required = False

    def clean_monthly_salary(self):
        return self.cleaned_data.get('monthly_salary') or 0

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.ROLE_ADMIN
        user.is_superuser = False
        temp_password = generate_temp_password()
        user.set_password(temp_password)
        user.must_change_password = True
        user.generated_temp_password = temp_password
        if commit:
            user.save()
        return user


class ForgotPasswordForm(forms.Form):
    username = forms.CharField(
        max_length=150,
        label='Username',
        widget=forms.TextInput(attrs={'placeholder': 'Enter your portal username', 'autofocus': True}),
    )
    note = forms.CharField(
        max_length=255,
        required=False,
        label='Note / Reason (Optional)',
        widget=forms.TextInput(attrs={'placeholder': 'e.g. Forgot password / New device'}),
    )


class ForcePasswordChangeForm(SetPasswordForm):
    pass


class AdminUpdateForm(_SupervisorCleanMixin, forms.ModelForm):
    first_name = forms.CharField(max_length=80, required=True, label='First Name')
    last_name = forms.CharField(max_length=80, required=False, label='Last Name')
    email = forms.EmailField(required=False)

    class Meta:
        model = User
        fields = (
            'username',
            'first_name',
            'last_name',
            'employee_code',
            'phone',
            'alternate_phone',
            'email',
            'aadhaar_number',
            'assigned_project',
            'site_name',
            'joining_date',
            'monthly_salary',
            'address',
            'city',
            'taluka',
            'district',
            'state',
            'pincode',
            'photo',
            'is_active',
            'can_manage_labour',
            'can_manage_payroll',
            'can_manage_finance',
            'can_manage_projects',
            'can_manage_supervisors',
        )
        labels = {
            'employee_code': 'Admin ID / Code',
            'site_name': 'Department / Designation',
        }
        widgets = {
            'employee_code': forms.TextInput(attrs={'placeholder': 'e.g. ADM-001', 'class': 'text-uppercase'}),
            'phone': forms.TextInput(attrs={'placeholder': '+91 9876543210', 'maxlength': '14', 'inputmode': 'tel'}),
            'alternate_phone': forms.TextInput(attrs={'placeholder': 'Optional emergency number'}),
            'aadhaar_number': forms.TextInput(attrs={'placeholder': 'XXXX XXXX XXXX', 'maxlength': '14', 'inputmode': 'numeric'}),
            'site_name': forms.TextInput(attrs={'placeholder': 'e.g. Accounts Admin / Site Admin / HR Admin'}),
            'joining_date': forms.DateInput(attrs={'type': 'date'}),
            'monthly_salary': forms.NumberInput(attrs={'step': '0.01', 'min': '0'}),
            'address': forms.Textarea(attrs={'rows': 2, 'placeholder': 'House / Street / Landmark...'}),
            'city': forms.TextInput(attrs={'placeholder': 'Village / Town / City', 'class': 'text-capitalize'}),
            'taluka': forms.TextInput(attrs={'placeholder': 'Taluka / Tehsil / Block', 'class': 'text-capitalize'}),
            'district': forms.TextInput(attrs={'placeholder': 'Select or type District', 'list': 'districtSuggestions', 'class': 'text-capitalize'}),
            'state': forms.Select(choices=INDIAN_STATES),
            'pincode': forms.TextInput(attrs={'placeholder': '6-digit PIN (auto-fills)', 'maxlength': '6', 'inputmode': 'numeric'}),
            'photo': forms.ClearableFileInput(attrs={'accept': 'image/*', 'capture': 'user'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_project'].queryset = Project.objects.all()
        self.fields['assigned_project'].required = False
        self.fields['assigned_project'].empty_label = '-- All Projects / General --'
        self.fields['monthly_salary'].required = False

    def clean_monthly_salary(self):
        return self.cleaned_data.get('monthly_salary') or 0

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.ROLE_SUPERVISOR
        temp_password = generate_temp_password()
        user.set_password(temp_password)
        user.must_change_password = True
        user.generated_temp_password = temp_password
        if commit:
            user.save()
        return user


class SupervisorUpdateForm(_SupervisorCleanMixin, forms.ModelForm):
    first_name = forms.CharField(max_length=80, required=True, label='First Name')
    last_name = forms.CharField(max_length=80, required=False, label='Last Name')
    email = forms.EmailField(required=False)

    class Meta:
        model = User
        fields = (
            'username',
            'first_name',
            'last_name',
            'employee_code',
            'phone',
            'alternate_phone',
            'email',
            'aadhaar_number',
            'assigned_project',
            'site_name',
            'joining_date',
            'monthly_salary',
            'address',
            'city',
            'taluka',
            'district',
            'state',
            'pincode',
            'photo',
            'is_active',
        )
        widgets = {
            'employee_code': forms.TextInput(attrs={'placeholder': 'e.g. SUP-001', 'class': 'text-uppercase'}),
            'phone': forms.TextInput(attrs={'placeholder': '+91 9876543210', 'maxlength': '14', 'inputmode': 'tel'}),
            'alternate_phone': forms.TextInput(attrs={'placeholder': 'Optional emergency number'}),
            'aadhaar_number': forms.TextInput(attrs={'placeholder': 'XXXX XXXX XXXX', 'maxlength': '14', 'inputmode': 'numeric'}),
            'site_name': forms.TextInput(attrs={'placeholder': 'e.g. Wing A / Civil Dept'}),
            'joining_date': forms.DateInput(attrs={'type': 'date'}),
            'monthly_salary': forms.NumberInput(attrs={'step': '0.01', 'min': '0'}),
            'address': forms.Textarea(attrs={'rows': 2, 'placeholder': 'House / Street / Landmark...'}),
            'city': forms.TextInput(attrs={'placeholder': 'Village / Town / City', 'class': 'text-capitalize'}),
            'taluka': forms.TextInput(attrs={'placeholder': 'Taluka / Tehsil / Block', 'class': 'text-capitalize'}),
            'district': forms.TextInput(attrs={'placeholder': 'Select or type District', 'list': 'districtSuggestions', 'class': 'text-capitalize'}),
            'state': forms.Select(choices=INDIAN_STATES),
            'pincode': forms.TextInput(attrs={'placeholder': '6-digit PIN (auto-fills)', 'maxlength': '6', 'inputmode': 'numeric'}),
            'photo': forms.ClearableFileInput(attrs={'accept': 'image/*', 'capture': 'user'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_project'].queryset = Project.objects.all()
        self.fields['assigned_project'].required = False
        self.fields['assigned_project'].empty_label = '-- Select Project / Site --'


class AdminCreationForm(_SupervisorCleanMixin, forms.ModelForm):
    first_name = forms.CharField(max_length=80, required=True, label='First Name')
    last_name = forms.CharField(max_length=80, required=False, label='Last Name')
    email = forms.EmailField(required=False)

    class Meta:
        model = User
        fields = (
            'username',
            'first_name',
            'last_name',
            'employee_code',
            'phone',
            'alternate_phone',
            'email',
            'aadhaar_number',
            'assigned_project',
            'site_name',
            'joining_date',
            'monthly_salary',
            'address',
            'city',
            'taluka',
            'district',
            'state',
            'pincode',
            'photo',
            'can_manage_labour',
            'can_manage_payroll',
            'can_manage_finance',
            'can_manage_projects',
            'can_manage_supervisors',
        )
        labels = {
            'employee_code': 'Admin ID / Code',
            'site_name': 'Department / Designation',
        }
        widgets = {
            'employee_code': forms.TextInput(attrs={'placeholder': 'e.g. ADM-001', 'class': 'text-uppercase'}),
            'phone': forms.TextInput(attrs={'placeholder': '+91 9876543210', 'maxlength': '14', 'inputmode': 'tel'}),
            'alternate_phone': forms.TextInput(attrs={'placeholder': 'Optional emergency number'}),
            'aadhaar_number': forms.TextInput(attrs={'placeholder': 'XXXX XXXX XXXX', 'maxlength': '14', 'inputmode': 'numeric'}),
            'site_name': forms.TextInput(attrs={'placeholder': 'e.g. Accounts Admin / Site Admin / HR Admin'}),
            'joining_date': forms.DateInput(attrs={'type': 'date'}),
            'monthly_salary': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'e.g. 40000'}),
            'address': forms.Textarea(attrs={'rows': 2, 'placeholder': 'House / Street / Landmark...'}),
            'city': forms.TextInput(attrs={'placeholder': 'Village / Town / City', 'class': 'text-capitalize'}),
            'taluka': forms.TextInput(attrs={'placeholder': 'Taluka / Tehsil / Block', 'class': 'text-capitalize'}),
            'district': forms.TextInput(attrs={'placeholder': 'Select or type District', 'list': 'districtSuggestions', 'class': 'text-capitalize'}),
            'state': forms.Select(choices=INDIAN_STATES),
            'pincode': forms.TextInput(attrs={'placeholder': '6-digit PIN (auto-fills)', 'maxlength': '6', 'inputmode': 'numeric'}),
            'photo': forms.ClearableFileInput(attrs={'accept': 'image/*', 'capture': 'user'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_project'].queryset = Project.objects.all()
        self.fields['assigned_project'].required = False
        self.fields['assigned_project'].empty_label = '-- All Projects / General --'
        self.fields['monthly_salary'].required = False

    def clean_monthly_salary(self):
        return self.cleaned_data.get('monthly_salary') or 0

    def save(self, commit=True):
        user = super().save(commit=False)
        user.role = User.ROLE_ADMIN
        user.is_superuser = False
        temp_password = generate_temp_password()
        user.set_password(temp_password)
        user.must_change_password = True
        user.generated_temp_password = temp_password
        if commit:
            user.save()
        return user


class ForgotPasswordForm(forms.Form):
    username = forms.CharField(
        max_length=150,
        label='Username',
        widget=forms.TextInput(attrs={'placeholder': 'Enter your portal username', 'autofocus': True}),
    )
    note = forms.CharField(
        max_length=255,
        required=False,
        label='Note / Reason (Optional)',
        widget=forms.TextInput(attrs={'placeholder': 'e.g. Forgot password / New device'}),
    )


class ForcePasswordChangeForm(SetPasswordForm):
    pass


class AdminUpdateForm(_SupervisorCleanMixin, forms.ModelForm):
    first_name = forms.CharField(max_length=80, required=True, label='First Name')
    last_name = forms.CharField(max_length=80, required=False, label='Last Name')
    email = forms.EmailField(required=False)

    class Meta:
        model = User
        fields = (
            'username',
            'first_name',
            'last_name',
            'employee_code',
            'phone',
            'alternate_phone',
            'email',
            'aadhaar_number',
            'assigned_project',
            'site_name',
            'joining_date',
            'monthly_salary',
            'address',
            'city',
            'taluka',
            'district',
            'state',
            'pincode',
            'photo',
            'is_active',
            'can_manage_labour',
            'can_manage_payroll',
            'can_manage_finance',
            'can_manage_projects',
            'can_manage_supervisors',
        )
        labels = {
            'employee_code': 'Admin ID / Code',
            'site_name': 'Department / Designation',
        }
        widgets = {
            'employee_code': forms.TextInput(attrs={'placeholder': 'e.g. ADM-001', 'class': 'text-uppercase'}),
            'phone': forms.TextInput(attrs={'placeholder': '+91 9876543210', 'maxlength': '14', 'inputmode': 'tel'}),
            'alternate_phone': forms.TextInput(attrs={'placeholder': 'Optional emergency number'}),
            'aadhaar_number': forms.TextInput(attrs={'placeholder': 'XXXX XXXX XXXX', 'maxlength': '14', 'inputmode': 'numeric'}),
            'site_name': forms.TextInput(attrs={'placeholder': 'e.g. Accounts Admin / Site Admin / HR Admin'}),
            'joining_date': forms.DateInput(attrs={'type': 'date'}),
            'monthly_salary': forms.NumberInput(attrs={'step': '0.01', 'min': '0'}),
            'address': forms.Textarea(attrs={'rows': 2, 'placeholder': 'House / Street / Landmark...'}),
            'city': forms.TextInput(attrs={'placeholder': 'Village / Town / City', 'class': 'text-capitalize'}),
            'taluka': forms.TextInput(attrs={'placeholder': 'Taluka / Tehsil / Block', 'class': 'text-capitalize'}),
            'district': forms.TextInput(attrs={'placeholder': 'Select or type District', 'list': 'districtSuggestions', 'class': 'text-capitalize'}),
            'state': forms.Select(choices=INDIAN_STATES),
            'pincode': forms.TextInput(attrs={'placeholder': '6-digit PIN (auto-fills)', 'maxlength': '6', 'inputmode': 'numeric'}),
            'photo': forms.ClearableFileInput(attrs={'accept': 'image/*', 'capture': 'user'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['assigned_project'].queryset = Project.objects.all()
        self.fields['assigned_project'].required = False
        self.fields['assigned_project'].empty_label = '-- All Projects / General --'
        self.fields['monthly_salary'].required = False

    def clean_monthly_salary(self):
        return self.cleaned_data.get('monthly_salary') or 0
