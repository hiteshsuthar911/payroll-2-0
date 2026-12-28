from django import forms
from .models import ClientPayment, Project, ProjectPlan, WorkProgress


class ProjectForm(forms.ModelForm):
    class Meta:
        model = Project
        fields = (
            'name',
            'project_type',
            'client_name',
            'client_phone',
            'location',
            'contract_amount',
            'start_date',
            'status',
            'notes',
        )
        widgets = {
            'start_date': forms.DateInput(attrs={'type': 'date'}),
            'contract_amount': forms.NumberInput(attrs={'step': '0.01', 'min': '0', 'placeholder': 'e.g. 2500000'}),
            'notes': forms.Textarea(attrs={'rows': 2}),
        }


class ClientPaymentForm(forms.ModelForm):
    class Meta:
        model = ClientPayment
        fields = ('project', 'amount', 'payment_date', 'payment_mode', 'reference_number', 'notes')
        widgets = {
            'payment_date': forms.DateInput(attrs={'type': 'date'}),
            'amount': forms.NumberInput(attrs={'step': '0.01', 'min': '0'}),
            'notes': forms.Textarea(attrs={'rows': 2}),
        }


class WorkProgressForm(forms.ModelForm):
    class Meta:
        model = WorkProgress
        fields = (
            'project',
            'task_category',
            'task_name',
            'step_name',
            'task_details',
            'wing',
            'floor',
            'flat_or_unit',
            'location',
            'skilled_workers',
            'unskilled_workers',
            'cement_bags',
            'status',
            'work_date',
            'completed_date',
            'completion_percent',
            'url_link',
            'file1',
            'file2',
            'file3',
            'file4',
        )
        widgets = {
            'task_category': forms.TextInput(attrs={'placeholder': 'e.g. Site, Civil, Interior, MEP'}),
            'task_name': forms.TextInput(attrs={'placeholder': 'e.g. Plaster, RCC, Aluform, Brickwork, Carpenter'}),
            'step_name': forms.TextInput(attrs={'placeholder': 'e.g. Single Coat, Bedroom door fitting'}),
            'task_details': forms.Textarea(attrs={'rows': 2, 'placeholder': 'e.g. Fire shaft, West side Elevation, 4 no duct'}),
            'wing': forms.TextInput(attrs={'placeholder': 'e.g. Wing A / AVI-C Wing'}),
            'floor': forms.TextInput(attrs={'placeholder': 'e.g. 0, 1, 25, 30'}),
            'flat_or_unit': forms.TextInput(attrs={'placeholder': 'e.g. 2504, 2701, -'}),
            'location': forms.TextInput(attrs={'placeholder': 'e.g. Lobby, Lift Shaft, Duct, Terrace'}),
            'work_date': forms.DateInput(attrs={'type': 'date'}),
            'completed_date': forms.DateInput(attrs={'type': 'date'}),
            'completion_percent': forms.NumberInput(attrs={'min': '0', 'max': '100'}),
            'url_link': forms.URLInput(attrs={'placeholder': 'https://... (optional)'}),
            'file1': forms.ClearableFileInput(attrs={'accept': 'image/*', 'capture': 'environment'}),
            'file2': forms.ClearableFileInput(attrs={'accept': 'image/*', 'capture': 'environment'}),
            'file3': forms.ClearableFileInput(attrs={'accept': 'image/*', 'capture': 'environment'}),
            'file4': forms.ClearableFileInput(attrs={'accept': 'image/*', 'capture': 'environment'}),
        }


class ProjectPlanForm(forms.ModelForm):
    class Meta:
        model = ProjectPlan
        fields = ('project', 'plan_type', 'title', 'wing_floor', 'plan_file', 'notes')
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'e.g. 3rd Floor Electrical Layout'}),
            'wing_floor': forms.TextInput(attrs={'placeholder': 'e.g. Wing A / 3rd Floor'}),
            'notes': forms.Textarea(attrs={'rows': 2}),
        }
