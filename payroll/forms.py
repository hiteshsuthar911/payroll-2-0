import calendar
from django import forms
from django.utils import timezone

from labour.models import Labour
from .models import WageTransfer


class WageTransferForm(forms.ModelForm):
    for_month = forms.ChoiceField(
        choices=[(i, calendar.month_name[i]) for i in range(1, 13)],
        label='For Month',
    )

    class Meta:
        model = WageTransfer
        fields = (
            'labour',
            'for_month',
            'for_year',
            'payment_method',
            'amount',
            'transfer_date',
            'reference_number',
            'status',
            'notes',
        )
        labels = {
            'labour': 'Select Labour',
            'for_year': 'For Year',
            'payment_method': 'Payment Mode',
            'amount': 'Amount (₹)',
            'transfer_date': 'Transfer Date',
            'reference_number': 'UTR / UPI Reference No.',
            'status': 'Transfer Status',
            'notes': 'Note & Remark',
        }
        widgets = {
            'transfer_date': forms.DateInput(attrs={'type': 'date'}),
            'amount': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': '0.00'}),
            'reference_number': forms.TextInput(attrs={'placeholder': 'UTR / UPI Transaction ID'}),
            'notes': forms.Textarea(attrs={'rows': 2, 'placeholder': 'Enter note or remark...'}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['labour'].queryset = Labour.objects.filter(is_active=True)
        if not self.initial.get('transfer_date'):
            self.initial['transfer_date'] = timezone.localdate()

    def clean_for_month(self):
        return int(self.cleaned_data['for_month'])
