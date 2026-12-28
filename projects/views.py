import csv
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import module_required
from attendance.models import Attendance
from finance.models import Challan, Expense

from .forms import ClientPaymentForm, ProjectForm, ProjectPlanForm, WorkProgressForm
from .models import ClientPayment, Project, ProjectPlan, WorkProgress


@module_required('can_manage_projects')
def project_list(request):
    if request.method == 'POST':
        form = ProjectForm(request.POST)
        if form.is_valid():
            proj = form.save()
            messages.success(request, f'Project "{proj.name}" created.')
            return redirect('project_list')
    else:
        form = ProjectForm()

    ptype = request.GET.get('type', '')
    status_filter = request.GET.get('status', '')
    q = request.GET.get('q', '').strip()

    projects = Project.objects.all()
    if ptype:
        projects = projects.filter(project_type=ptype)
    if status_filter:
        projects = projects.filter(status=status_filter)
    if q:
        projects = projects.filter(
            Q(name__icontains=q) | Q(client_name__icontains=q) | Q(location__icontains=q)
        )

    if request.GET.get('export') == 'csv':
        resp = HttpResponse(content_type='text/csv')
        resp['Content-Disposition'] = 'attachment; filename="projects_list.csv"'
        writer = csv.writer(resp)
        writer.writerow(['Project Name', 'Type', 'Client', 'Client Phone', 'Location', 'Contract Value', 'Start Date', 'Status'])
        for p in projects:
            writer.writerow([
                p.name, p.get_project_type_display(), p.client_name, p.client_phone,
                p.location, p.contract_amount, p.start_date, p.get_status_display(),
            ])
        return resp

    total_contract = projects.aggregate(total=Sum('contract_amount'))['total'] or Decimal('0.00')
    active_count = projects.filter(status=Project.STATUS_ACTIVE).count()
    completed_count = projects.filter(status=Project.STATUS_COMPLETED).count()

    return render(request, 'projects/project_list.html', {
        'projects': projects,
        'form': form,
        'ptype': ptype,
        'status_filter': status_filter,
        'q': q,
        'project_types': Project.TYPE_CHOICES,
        'status_choices': Project.STATUS_CHOICES,
        'total_projects': projects.count(),
        'active_count': active_count,
        'completed_count': completed_count,
        'total_contract': total_contract,
    })


@module_required('can_manage_projects')
def project_edit(request, pk):
    proj = get_object_or_404(Project, pk=pk)
    if request.method == 'POST':
        form = ProjectForm(request.POST, instance=proj)
        if form.is_valid():
            form.save()
            messages.success(request, f'Project "{proj.name}" updated.')
            return redirect('project_list')
    else:
        form = ProjectForm(instance=proj)
    return render(request, 'projects/project_edit.html', {'form': form, 'project': proj})


@module_required('can_manage_projects')
def project_delete(request, pk):
    proj = get_object_or_404(Project, pk=pk)
    if request.method == 'POST':
        name = proj.name
        proj.delete()
        messages.success(request, f'Project "{name}" deleted.')
    return redirect('project_list')


@module_required('can_manage_projects')
def project_pnl(request):
    ptype = request.GET.get('type', '')
    status = request.GET.get('status', '')
    q = request.GET.get('q', '').strip()
    projects = Project.objects.all()
    if ptype:
        projects = projects.filter(project_type=ptype)
    if status:
        projects = projects.filter(status=status)
    if q:
        projects = projects.filter(Q(name__icontains=q) | Q(client_name__icontains=q))

    proj_list = list(projects)
    proj_ids = [p.id for p in proj_list]

    rec_map = dict(
        ClientPayment.objects.filter(project_id__in=proj_ids)
        .values_list('project_id')
        .annotate(total=Sum('amount'))
    )
    chal_map = dict(
        Challan.objects.filter(project_id__in=proj_ids)
        .values_list('project_id')
        .annotate(total=Sum('amount'))
    )
    exp_map = dict(
        Expense.objects.filter(project_id__in=proj_ids)
        .values_list('project_id')
        .annotate(total=Sum('amount'))
    )
    lab_map = {}
    for att in Attendance.objects.filter(project_id__in=proj_ids).select_related('labour'):
        lab_map[att.project_id] = lab_map.get(att.project_id, Decimal('0.00')) + att.wage_earned

    rows = []
    tot_contract = Decimal('0.00')
    tot_received = Decimal('0.00')
    tot_labour = Decimal('0.00')
    tot_challan = Decimal('0.00')
    tot_expense = Decimal('0.00')
    tot_cost = Decimal('0.00')
    tot_profit = Decimal('0.00')
    tot_pending = Decimal('0.00')

    for p in proj_list:
        received = rec_map.get(p.id) or Decimal('0.00')
        labour_cost = lab_map.get(p.id) or Decimal('0.00')
        challan_cost = chal_map.get(p.id) or Decimal('0.00')
        expense_cost = exp_map.get(p.id) or Decimal('0.00')
        total_cost = labour_cost + challan_cost + expense_cost
        net_profit = received - total_cost
        projected_profit = p.contract_amount - total_cost
        pending_receivable = max(Decimal('0.00'), p.contract_amount - received)

        rows.append({
            'project': p,
            'received': received,
            'pending_receivable': pending_receivable,
            'labour_cost': labour_cost,
            'challan_cost': challan_cost,
            'expense_cost': expense_cost,
            'total_cost': total_cost,
            'net_profit': net_profit,
            'projected_profit': projected_profit,
        })

        tot_contract += p.contract_amount
        tot_received += received
        tot_pending += pending_receivable
        tot_labour += labour_cost
        tot_challan += challan_cost
        tot_expense += expense_cost
        tot_cost += total_cost
        tot_profit += net_profit

    if request.GET.get('export') == 'csv':
        resp = HttpResponse(content_type='text/csv')
        resp['Content-Disposition'] = 'attachment; filename="project_profit_loss.csv"'
        writer = csv.writer(resp)
        writer.writerow(['Project', 'Type', 'Contract', 'Client Received', 'Pending Receivable', 'Labour Cost', 'Challans', 'Expenses', 'Total Cost', 'Net Profit/Loss'])
        for r in rows:
            writer.writerow([r['project'].name, r['project'].get_project_type_display(), r['project'].contract_amount, r['received'], r['pending_receivable'], r['labour_cost'], r['challan_cost'], r['expense_cost'], r['total_cost'], r['net_profit']])
        return resp

    return render(request, 'projects/project_pnl.html', {
        'rows': rows,
        'ptype': ptype,
        'status': status,
        'q': q,
        'project_types': Project.TYPE_CHOICES,
        'status_choices': Project.STATUS_CHOICES,
        'totals': {
            'contract': tot_contract,
            'received': tot_received,
            'pending': tot_pending,
            'labour': tot_labour,
            'challan': tot_challan,
            'expense': tot_expense,
            'cost': tot_cost,
            'profit': tot_profit,
        },
    })


@module_required('can_manage_projects')
def client_payment_list(request):
    if request.method == 'POST':
        form = ClientPaymentForm(request.POST)
        if form.is_valid():
            cp = form.save(commit=False)
            cp.received_by = request.user
            cp.save()
            messages.success(request, f'Recorded ₹{cp.amount} received for "{cp.project.name}".')
            return redirect('client_payment_list')
    else:
        form = ClientPaymentForm()

    project_id = request.GET.get('project', '')
    mode_filter = request.GET.get('mode', '')
    from_date = request.GET.get('from_date', '')
    to_date = request.GET.get('to_date', '')
    q = request.GET.get('q', '').strip()

    payments = ClientPayment.objects.select_related('project', 'received_by')
    projects_qs = Project.objects.all()
    if project_id:
        payments = payments.filter(project_id=project_id)
        projects_qs = projects_qs.filter(pk=project_id)
    if mode_filter:
        payments = payments.filter(payment_mode=mode_filter)
    if from_date:
        payments = payments.filter(payment_date__gte=from_date)
    if to_date:
        payments = payments.filter(payment_date__lte=to_date)
    if q:
        payments = payments.filter(
            Q(project__name__icontains=q)
            | Q(reference_number__icontains=q)
            | Q(notes__icontains=q)
        )

    if request.GET.get('export') == 'csv':
        resp = HttpResponse(content_type='text/csv')
        resp['Content-Disposition'] = 'attachment; filename="client_payments.csv"'
        writer = csv.writer(resp)
        writer.writerow(['Date', 'Project', 'Mode', 'Reference', 'Milestone / Notes', 'Received By', 'Amount'])
        for cp in payments:
            writer.writerow([
                cp.payment_date, cp.project.name, cp.get_payment_mode_display(),
                cp.reference_number, cp.notes, cp.received_by.username if cp.received_by else '', cp.amount,
            ])
        return resp

    total_received = payments.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    total_contract = projects_qs.aggregate(total=Sum('contract_amount'))['total'] or Decimal('0.00')
    all_received_for_scope = ClientPayment.objects.filter(project__in=projects_qs).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    pending_receivables = max(Decimal('0.00'), total_contract - all_received_for_scope)

    return render(request, 'projects/client_payment_list.html', {
        'payments': payments,
        'form': form,
        'projects': Project.objects.all(),
        'project_id': project_id,
        'mode_filter': mode_filter,
        'from_date': from_date,
        'to_date': to_date,
        'q': q,
        'mode_choices': ClientPayment.MODE_CHOICES,
        'payment_count': payments.count(),
        'total_received': total_received,
        'total_contract': total_contract,
        'pending_receivables': pending_receivables,
    })


@module_required('can_manage_projects')
def client_payment_edit(request, pk):
    cp = get_object_or_404(ClientPayment, pk=pk)
    if request.method == 'POST':
        form = ClientPaymentForm(request.POST, instance=cp)
        if form.is_valid():
            form.save()
            messages.success(request, 'Client payment updated.')
            return redirect('client_payment_list')
    else:
        form = ClientPaymentForm(instance=cp)
    return render(request, 'projects/client_payment_edit.html', {'form': form, 'payment': cp})


@module_required('can_manage_projects')
def client_payment_delete(request, pk):
    cp = get_object_or_404(ClientPayment, pk=pk)
    if request.method == 'POST':
        cp.delete()
        messages.success(request, 'Client payment deleted.')
    return redirect('client_payment_list')


@login_required
def work_progress_list(request):
    if request.method == 'POST':
        if request.POST.get('action_type') == 'bulk_status':
            ids = request.POST.getlist('selected_ids')
            new_status = request.POST.get('bulk_status', '')
            if ids and new_status in (WorkProgress.STATUS_ONGOING, WorkProgress.STATUS_COMPLETED, WorkProgress.STATUS_PENDING):
                qs = WorkProgress.objects.filter(pk__in=ids)
                if new_status == WorkProgress.STATUS_COMPLETED:
                    qs.update(status=new_status, completed_date=timezone.localdate(), completion_percent=100)
                else:
                    qs.update(status=new_status)
                messages.success(request, f'Updated status for {qs.count()} task(s).')
            return redirect('work_progress_list')

        form = WorkProgressForm(request.POST, request.FILES)
        if form.is_valid():
            wp = form.save(commit=False)
            wp.logged_by = request.user
            if wp.status == WorkProgress.STATUS_COMPLETED and not wp.completed_date:
                wp.completed_date = timezone.localdate()
            wp.save()
            messages.success(request, f'Work task "{wp.task_name}" logged.')
            return redirect('work_progress_list')
    else:
        form = WorkProgressForm()

    project_id = request.GET.get('project', '')
    status_filter = request.GET.get('status', '')
    from_date = request.GET.get('from_date', '')
    to_date = request.GET.get('to_date', '')
    q = request.GET.get('q', '').strip()

    progress_items = WorkProgress.objects.select_related('project', 'logged_by')
    if project_id:
        progress_items = progress_items.filter(project_id=project_id)
    if status_filter in (WorkProgress.STATUS_ONGOING, WorkProgress.STATUS_COMPLETED, WorkProgress.STATUS_PENDING):
        progress_items = progress_items.filter(status=status_filter)
    if from_date:
        progress_items = progress_items.filter(work_date__gte=from_date)
    if to_date:
        progress_items = progress_items.filter(work_date__lte=to_date)
    if q:
        progress_items = progress_items.filter(
            Q(task_name__icontains=q)
            | Q(step_name__icontains=q)
            | Q(wing__icontains=q)
            | Q(flat_or_unit__icontains=q)
            | Q(project__name__icontains=q)
        )

    if request.GET.get('export') == 'csv':
        resp = HttpResponse(content_type='text/csv')
        resp['Content-Disposition'] = 'attachment; filename="work_progress.csv"'
        writer = csv.writer(resp)
        writer.writerow(['Entry Date', 'Project', 'Wing', 'Floor', 'Flat', 'Category', 'Task', 'Step', 'Skilled', 'Unskilled', 'Cement Bags', 'Status', 'Completion %', 'Completed Date'])
        for wp in progress_items:
            writer.writerow([
                wp.work_date, wp.project.name, wp.wing, wp.floor, wp.flat_or_unit,
                wp.task_category, wp.task_name, wp.step_name,
                wp.skilled_workers, wp.unskilled_workers, wp.cement_bags,
                wp.get_status_display(), wp.completion_percent, wp.completed_date or '',
            ])
        return resp

    total_tasks = progress_items.count()
    ongoing_count = progress_items.filter(status=WorkProgress.STATUS_ONGOING).count()
    completed_count = progress_items.filter(status=WorkProgress.STATUS_COMPLETED).count()
    pending_count = progress_items.filter(status=WorkProgress.STATUS_PENDING).count()
    total_cement = progress_items.aggregate(total=Sum('cement_bags'))['total'] or 0

    return render(request, 'projects/work_progress_list.html', {
        'progress_items': progress_items,
        'form': form,
        'projects': Project.objects.all(),
        'project_id': project_id,
        'status_filter': status_filter,
        'from_date': from_date,
        'to_date': to_date,
        'q': q,
        'status_choices': WorkProgress.STATUS_CHOICES,
        'total_tasks': total_tasks,
        'ongoing_count': ongoing_count,
        'completed_count': completed_count,
        'pending_count': pending_count,
        'total_cement': total_cement,
    })


@login_required
def work_progress_edit(request, pk):
    wp = get_object_or_404(WorkProgress, pk=pk)
    if request.method == 'POST':
        form = WorkProgressForm(request.POST, request.FILES, instance=wp)
        if form.is_valid():
            obj = form.save(commit=False)
            if obj.status == WorkProgress.STATUS_COMPLETED and not obj.completed_date:
                obj.completed_date = timezone.localdate()
            obj.save()
            messages.success(request, f'Work task "{wp.task_name}" updated.')
            return redirect('work_progress_list')
    else:
        form = WorkProgressForm(instance=wp)
    return render(request, 'projects/work_progress_edit.html', {'form': form, 'wp': wp})


@login_required
def work_progress_delete(request, pk):
    wp = get_object_or_404(WorkProgress, pk=pk)
    if request.method == 'POST':
        wp.delete()
        messages.success(request, 'Work progress entry deleted.')
    return redirect('work_progress_list')


@login_required
def project_plan_list(request):
    if request.method == 'POST':
        form = ProjectPlanForm(request.POST, request.FILES)
        if form.is_valid():
            plan = form.save(commit=False)
            plan.uploaded_by = request.user
            plan.save()
            messages.success(request, f'Plan "{plan.title}" uploaded.')
            return redirect('project_plan_list')
    else:
        form = ProjectPlanForm()

    project_id = request.GET.get('project', '')
    plan_type = request.GET.get('plan_type', '')
    q = request.GET.get('q', '').strip()
    plans = ProjectPlan.objects.select_related('project', 'uploaded_by')
    if project_id:
        plans = plans.filter(project_id=project_id)
    if plan_type:
        plans = plans.filter(plan_type=plan_type)
    if q:
        plans = plans.filter(
            Q(title__icontains=q) | Q(wing_floor__icontains=q) | Q(project__name__icontains=q)
        )

    total_plans = plans.count()
    projects_covered = plans.values('project_id').distinct().count()

    return render(request, 'projects/plan_list.html', {
        'plans': plans,
        'form': form,
        'projects': Project.objects.all(),
        'project_id': project_id,
        'plan_type': plan_type,
        'q': q,
        'plan_types': ProjectPlan.PLAN_TYPE_CHOICES,
        'total_plans': total_plans,
        'projects_covered': projects_covered,
    })


@login_required
def project_plan_delete(request, pk):
    plan = get_object_or_404(ProjectPlan, pk=pk)
    if request.method == 'POST':
        plan.delete()
        messages.success(request, 'Plan deleted.')
    return redirect('project_plan_list')
