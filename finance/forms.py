from django import forms
from accounts.models import User
from labour.models import Labour
from projects.models import Project
from .models import Advance, Challan, Expense, SupervisorPettyCash


class ExpenseForm(forms.ModelForm):
    class Meta:
        model = Expense
        fields = ('project', 'labour', 'category', 'amount', 'expense_date', 'notes')
        labels = {
            'project': 'Project / Site',
            'labour': 'Labour / Company',
            'category': 'Category',
            'amount': 'Amount (₹)',
            'expense_date': 'Date',
            'notes': 'Remarks / Note',
        }
        widgets = {
            'expense_date': forms.DateInput(attrs={'type': 'date'}),
            'amount': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'e.g. 50'}),
            'notes': forms.TextInput(attrs={'placeholder': 'e.g. Morning chai, auto fare to site'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['project'].queryset = Project.objects.all()
        self.fields['project'].required = False
        self.fields['project'].empty_label = 'General Company Overhead'
        self.fields['labour'].queryset = Labour.objects.filter(is_active=True)
        self.fields['labour'].required = False
        self.fields['labour'].empty_label = 'Company / Site Expense (General)'

    def save(self, commit=True):
        obj = super().save(commit=False)
        if not obj.title:
            obj.title = obj.get_category_display()
        if commit:
            obj.save()
        return obj


class ChallanForm(forms.ModelForm):
    class Meta:
        model = Challan
        fields = (
            'project',
            'wing',
            'order_ref',
            'challan_number',
            'invoice_no',
            'challan_date',
            'received_date',
            'supplier_name',
            'supplier_phone',
            'account_of',
            'vehicle_no',
            'driver_name',
            'driver_phone',
            'unloaded_by',
            'material_category',
            'material_item',
            'quantity_unit',
            'rate_per_unit',
            'gst_percent',
            'gst_amount',
            'transport_charge',
            'amount',
            'payment_mode',
            'paid_amount',
            'paid_date',
            'status',
            'url_link',
            'remarks',
            'photo',
            'photo2',
            'photo3',
            'photo4',
        )
        widgets = {
            'wing': forms.TextInput(attrs={'placeholder': 'e.g. Wing A / 3rd Floor'}),
            'order_ref': forms.TextInput(attrs={'placeholder': 'PO / Order Ref'}),
            'challan_number': forms.TextInput(attrs={'placeholder': 'E.G. CH-001', 'class': 'text-uppercase'}),
            'invoice_no': forms.TextInput(attrs={'placeholder': 'E.G. INV-2026-01', 'class': 'text-uppercase'}),
            'challan_date': forms.DateInput(attrs={'type': 'date'}),
            'received_date': forms.DateInput(attrs={'type': 'date'}),
            'supplier_name': forms.TextInput(attrs={'placeholder': 'E.G. SHREE CEMENT SUPPLIERS', 'class': 'text-uppercase'}),
            'supplier_phone': forms.TextInput(attrs={'placeholder': '+91 9876543210'}),
            'account_of': forms.TextInput(attrs={'placeholder': 'Company / Contractor / Client'}),
            'vehicle_no': forms.TextInput(attrs={'placeholder': 'E.G. MH02AB1234', 'class': 'text-uppercase'}),
            'driver_name': forms.TextInput(attrs={'placeholder': 'Driver full name'}),
            'driver_phone': forms.TextInput(attrs={'placeholder': 'Driver mobile'}),
            'unloaded_by': forms.TextInput(attrs={'placeholder': 'Supervisor / Storekeeper name'}),
            'material_item': forms.TextInput(attrs={'placeholder': 'E.G. CEMENT / SAND / STEEL', 'class': 'text-uppercase'}),
            'quantity_unit': forms.TextInput(attrs={'placeholder': 'e.g. 50 Bags / 2 Brass'}),
            'rate_per_unit': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'e.g. 350'}),
            'gst_percent': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'e.g. 18'}),
            'gst_amount': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': '0.00'}),
            'transport_charge': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': '0.00'}),
            'amount': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'e.g. 18500'}),
            'paid_amount': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': '0.00'}),
            'paid_date': forms.DateInput(attrs={'type': 'date'}),
            'url_link': forms.URLInput(attrs={'placeholder': 'https://... (optional)'}),
            'remarks': forms.TextInput(attrs={'placeholder': 'Site location / quality / remarks'}),
            'photo': forms.ClearableFileInput(attrs={'accept': 'image/*', 'capture': 'environment'}),
            'photo2': forms.ClearableFileInput(attrs={'accept': 'image/*', 'capture': 'environment'}),
            'photo3': forms.ClearableFileInput(attrs={'accept': 'image/*', 'capture': 'environment'}),
            'photo4': forms.ClearableFileInput(attrs={'accept': 'image/*', 'capture': 'environment'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for fname in ('amount', 'rate_per_unit', 'gst_percent', 'gst_amount', 'transport_charge', 'paid_amount'):
            self.fields[fname].required = False
        self.fields['project'].queryset = Project.objects.all()
        self.fields['project'].required = False
        self.fields['project'].empty_label = '-- General / Unassigned --'

    def clean_challan_number(self):
        return self.cleaned_data['challan_number'].strip().upper()

    def clean_invoice_no(self):
        return self.cleaned_data.get('invoice_no', '').strip().upper()

    def clean_supplier_name(self):
        return ' '.join(self.cleaned_data['supplier_name'].split()).upper()

    def clean_vehicle_no(self):
        return self.cleaned_data.get('vehicle_no', '').strip().upper()

    def clean_material_item(self):
        return ' '.join(self.cleaned_data['material_item'].split()).upper()

    def clean_amount(self):
        return self.cleaned_data.get('amount') or 0

    def clean_rate_per_unit(self):
        return self.cleaned_data.get('rate_per_unit') or 0

    def clean_gst_percent(self):
        return self.cleaned_data.get('gst_percent') or 0

    def clean_gst_amount(self):
        return self.cleaned_data.get('gst_amount') or 0

    def clean_transport_charge(self):
        return self.cleaned_data.get('transport_charge') or 0

    def clean_paid_amount(self):
        return self.cleaned_data.get('paid_amount') or 0


class AdvanceForm(forms.ModelForm):
    class Meta:
        model = Advance
        fields = ('labour', 'amount', 'advance_date', 'paid_via', 'reference_number', 'notes')
        labels = {
            'labour': 'Select Labour',
            'amount': 'Amount (₹)',
            'advance_date': 'Date',
            'paid_via': 'Payment Mode',
            'reference_number': 'UTR / Ref No',
            'notes': 'Note',
        }
        widgets = {
            'advance_date': forms.DateInput(attrs={'type': 'date'}),
            'amount': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'Advance amount'}),
            'reference_number': forms.TextInput(attrs={'placeholder': 'OPTIONAL FOR UPI/BANK'}),
            'notes': forms.TextInput(attrs={'placeholder': 'Reason / note'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['labour'].queryset = Labour.objects.filter(is_active=True)
        self.fields['labour'].empty_label = '-- Select --'


class SupervisorPettyCashForm(forms.ModelForm):
    class Meta:
        model = SupervisorPettyCash
        fields = ('supervisor', 'project', 'amount', 'given_date', 'payment_mode', 'notes')
        widgets = {
            'given_date': forms.DateInput(attrs={'type': 'date'}),
            'amount': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'e.g. 5000'}),
            'notes': forms.TextInput(attrs={'placeholder': 'SITE PETTY CASH / TRANSPORT / TEA'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['supervisor'].queryset = User.objects.filter(role=User.ROLE_SUPERVISOR, is_active=True)
        self.fields['project'].queryset = Project.objects.all()
        self.fields['project'].required = False
        self.fields['project'].empty_label = '-- General / All Sites --'
