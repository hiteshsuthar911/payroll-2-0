import csv
import re
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import module_required
from accounts.models import User, log_activity
from labour.models import Labour
from projects.models import Project, WorkProgress
from .forms import AdvanceForm, ChallanForm, ExpenseForm, SupervisorPettyCashForm
from .models import Advance, Challan, Expense, SupervisorPettyCash


@module_required('can_manage_finance')
def expense_list(request):
    today = timezone.localdate()
    if request.method == 'POST':
        form = ExpenseForm(request.POST)
        if form.is_valid():
            expense = form.save(commit=False)
            expense.added_by = request.user
            expense.save()
            messages.success(request, f'Miscellaneous expense (₹{expense.amount}) saved.')
            return redirect('expense_list')
    else:
        form = ExpenseForm()

    month_str = request.GET.get('month', today.strftime('%Y-%m'))
    category = request.GET.get('category', '')
    expenses = Expense.objects.select_related('added_by', 'labour', 'project')

    if month_str and '-' in month_str:
        try:
            yr, mo = map(int, month_str.split('-', 1))
            expenses = expenses.filter(expense_date__year=yr, expense_date__month=mo)
        except ValueError:
            pass
    if category:
        expenses = expenses.filter(category=category)

    total_expenses = expenses.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    return render(request, 'finance/expense_list.html', {
        'expenses': expenses,
        'form': form,
        'total_expenses': total_expenses,
        'category': category,
        'month_str': month_str,
        'categories': Expense.CATEGORY_CHOICES,
    })


@module_required('can_manage_finance')
def expense_edit(request, pk):
    expense = get_object_or_404(Expense, pk=pk)
    if request.method == 'POST':
        form = ExpenseForm(request.POST, instance=expense)
        if form.is_valid():
            form.save()
            messages.success(request, f'Expense "{expense.title}" updated.')
            return redirect('expense_list')
    else:
        form = ExpenseForm(instance=expense)
    return render(request, 'finance/expense_edit.html', {
        'form': form,
        'expense': expense,
    })


@module_required('can_manage_finance')
def expense_delete(request, pk):
    expense = get_object_or_404(Expense, pk=pk)
    if request.method == 'POST':
        title = expense.title
        expense.delete()
        messages.success(request, f'Expense "{title}" deleted.')
    return redirect('expense_list')


@module_required('can_manage_finance')
def challan_list(request):
    today = timezone.localdate()
    if request.method == 'POST':
        form = ChallanForm(request.POST, request.FILES)
        if form.is_valid():
            challan = form.save(commit=False)
            challan.created_by = request.user
            challan.save()
            messages.success(request, f'Challan "{challan.challan_number}" saved.')
            return redirect('challan_list')
    else:
        form = ChallanForm()

    month_str = request.GET.get('month', today.strftime('%Y-%m'))
    from_date = request.GET.get('from_date', '')
    to_date = request.GET.get('to_date', '')
    project_id = request.GET.get('project', '')
    status_filter = request.GET.get('status', '')
    category_filter = request.GET.get('category', '')
    q = request.GET.get('q', '').strip()
    challans = Challan.objects.select_related('created_by', 'project')

    if from_date or to_date:
        month_str = ''
        if from_date:
            challans = challans.filter(challan_date__gte=from_date)
        if to_date:
            challans = challans.filter(challan_date__lte=to_date)
    elif month_str and '-' in month_str:
        try:
            yr, mo = map(int, month_str.split('-', 1))
            challans = challans.filter(challan_date__year=yr, challan_date__month=mo)
        except ValueError:
            pass
    if project_id:
        challans = challans.filter(project_id=project_id)
    if status_filter:
        challans = challans.filter(status=status_filter)
    if category_filter:
        challans = challans.filter(material_category=category_filter)
    if q:
        challans = challans.filter(
            Q(challan_number__icontains=q)
            | Q(invoice_no__icontains=q)
            | Q(supplier_name__icontains=q)
            | Q(material_item__icontains=q)
            | Q(vehicle_no__icontains=q)
            | Q(driver_name__icontains=q)
        )

    if request.GET.get('export') == 'csv':
        resp = HttpResponse(content_type='text/csv')
        resp['Content-Disposition'] = 'attachment; filename="challans.csv"'
        writer = csv.writer(resp)
        writer.writerow(['Challan No', 'Invoice No', 'Date', 'Project', 'Supplier', 'Vehicle No', 'Driver', 'Category', 'Material', 'Qty', 'Rate', 'GST %', 'GST Amt', 'Transport', 'Total Amount', 'Paid Amount', 'Balance', 'Status'])
        for c in challans:
            writer.writerow([c.challan_number, c.invoice_no, c.challan_date, c.project.name if c.project else 'General', c.supplier_name, c.vehicle_no, c.driver_name, c.get_material_category_display(), c.material_item, c.quantity_unit, c.rate_per_unit, c.gst_percent, c.gst_amount, c.transport_charge, c.amount, c.paid_amount, c.balance_due, c.get_status_display()])
        return resp

    from projects.models import Project
    aggs = challans.aggregate(total=Sum('amount'), paid=Sum('paid_amount'))
    total_amount = aggs['total'] or Decimal('0.00')
    total_paid = aggs['paid'] or Decimal('0.00')
    total_balance = total_amount - total_paid

    return render(request, 'finance/challan_list.html', {
        'challans': challans,
        'form': form,
        'total_amount': total_amount,
        'total_paid': total_paid,
        'total_balance': total_balance,
        'challan_count': challans.count(),
        'month_str': month_str,
        'from_date': from_date,
        'to_date': to_date,
        'project_id': project_id,
        'status_filter': status_filter,
        'category_filter': category_filter,
        'projects': Project.objects.all(),
        'status_choices': Challan.STATUS_CHOICES,
        'material_categories': Challan.MATERIAL_CATEGORIES,
        'q': q,
    })


@module_required('can_manage_finance')
def challan_mark_paid(request, pk):
    challan = get_object_or_404(Challan, pk=pk)
    if request.method == 'POST':
        challan.status = Challan.STATUS_PAID
        challan.paid_amount = challan.amount
        challan.paid_date = timezone.localdate()
        challan.save(update_fields=['status', 'paid_amount', 'paid_date'])
        messages.success(request, f'Challan "{challan.challan_number}" marked as Paid.')
    return redirect('challan_list')


@module_required('can_manage_finance')
def challan_print(request, pk):
    challan = get_object_or_404(Challan, pk=pk)
    return render(request, 'finance/challan_print.html', {'challan': challan})


@module_required('can_manage_finance')
def challan_edit(request, pk):
    challan = get_object_or_404(Challan, pk=pk)
    if request.method == 'POST':
        form = ChallanForm(request.POST, request.FILES, instance=challan)
        if form.is_valid():
            form.save()
            messages.success(request, f'Challan "{challan.challan_number}" updated.')
            return redirect('challan_list')
    else:
        form = ChallanForm(instance=challan)
    return render(request, 'finance/challan_edit.html', {
        'form': form,
        'challan': challan,
    })


@module_required('can_manage_finance')
def challan_delete(request, pk):
    challan = get_object_or_404(Challan, pk=pk)
    if request.method == 'POST':
        num = challan.challan_number
        challan.delete()
        messages.success(request, f'Challan "{num}" deleted.')
    return redirect('challan_list')


@module_required('can_manage_finance')
def advance_record(request):
    if request.method == 'POST':
        form = AdvanceForm(request.POST)
        if form.is_valid():
            adv = form.save(commit=False)
            adv.added_by = request.user
            adv.save()
            messages.success(request, f'Advance of ₹{adv.amount} recorded for {adv.labour.full_name}.')
            return redirect('advance_record')
    else:
        form = AdvanceForm()

    advances = Advance.objects.select_related('labour', 'added_by')
    total_advances = advances.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    return render(request, 'finance/advance_record.html', {
        'form': form,
        'advances': advances,
        'total_advances': total_advances,
    })


@module_required('can_manage_finance')
def advance_by_labour(request):
    labours = Labour.objects.filter(is_active=True)
    labour_id = request.GET.get('labour', '')
    month_str = request.GET.get('month', '')
    selected_labour = None
    advances = Advance.objects.select_related('labour', 'added_by')

    if labour_id:
        selected_labour = get_object_or_404(Labour, pk=labour_id)
        advances = advances.filter(labour=selected_labour)
    if month_str and '-' in month_str:
        try:
            yr, mo = map(int, month_str.split('-', 1))
            advances = advances.filter(advance_date__year=yr, advance_date__month=mo)
        except ValueError:
            pass

    total_advances = advances.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')

    return render(request, 'finance/advance_by_labour.html', {
        'labours': labours,
        'selected_labour': selected_labour,
        'labour_id': labour_id,
        'month_str': month_str,
        'advances': advances,
        'total_advances': total_advances,
    })


@module_required('can_manage_finance')
def advance_edit(request, pk):
    adv = get_object_or_404(Advance, pk=pk)
    if request.method == 'POST':
        form = AdvanceForm(request.POST, instance=adv)
        if form.is_valid():
            form.save()
            messages.success(request, f'Advance for {adv.labour.full_name} updated.')
            return redirect('advance_by_labour')
    else:
        form = AdvanceForm(instance=adv)
    return render(request, 'finance/advance_edit.html', {
        'form': form,
        'advance': adv,
    })


@module_required('can_manage_finance')
def advance_delete(request, pk):
    adv = get_object_or_404(Advance, pk=pk)
    if request.method == 'POST':
        adv.delete()
        messages.success(request, 'Advance record deleted.')
    return redirect(request.META.get('HTTP_REFERER') or 'advance_record')


@module_required('can_manage_finance')
def petty_cash_list(request):
    if request.method == 'POST':
        form = SupervisorPettyCashForm(request.POST)
        if form.is_valid():
            pc = form.save(commit=False)
            pc.given_by = request.user
            pc.save()
            log_activity(request.user, 'CREATE', 'PettyCash', f'{pc.supervisor.username} ₹{pc.amount}')
            messages.success(request, f'Issued ₹{pc.amount} petty cash to {pc.supervisor.username}.')
            return redirect('petty_cash_list')
    else:
        form = SupervisorPettyCashForm()

    sup_id = request.GET.get('supervisor', '')
    entries = SupervisorPettyCash.objects.select_related('supervisor', 'project', 'given_by')
    if sup_id:
        entries = entries.filter(supervisor_id=sup_id)

    supervisors = User.objects.filter(role=User.ROLE_SUPERVISOR, is_active=True)
    given_map = dict(
        SupervisorPettyCash.objects.values_list('supervisor_id').annotate(total=Sum('amount'))
    )
    exp_map = dict(
        Expense.objects.filter(added_by__role=User.ROLE_SUPERVISOR)
        .values_list('added_by_id')
        .annotate(total=Sum('amount'))
    )
    adv_map = dict(
        Advance.objects.filter(added_by__role=User.ROLE_SUPERVISOR, paid_via='CASH')
        .values_list('added_by_id')
        .annotate(total=Sum('amount'))
    )

    wallet_rows = []
    tot_given = Decimal('0.00')
    tot_spent = Decimal('0.00')
    tot_balance = Decimal('0.00')
    for s in supervisors:
        given = given_map.get(s.id) or Decimal('0.00')
        spent = (exp_map.get(s.id) or Decimal('0.00')) + (adv_map.get(s.id) or Decimal('0.00'))
        bal = given - spent
        wallet_rows.append({'supervisor': s, 'given': given, 'spent': spent, 'balance': bal})
        tot_given += given
        tot_spent += spent
        tot_balance += bal

    return render(request, 'finance/petty_cash_list.html', {
        'form': form,
        'entries': entries,
        'wallet_rows': wallet_rows,
        'supervisors': supervisors,
        'sup_id': sup_id,
        'tot_given': tot_given,
        'tot_spent': tot_spent,
        'tot_balance': tot_balance,
    })


@module_required('can_manage_finance')
def petty_cash_delete(request, pk):
    pc = get_object_or_404(SupervisorPettyCash, pk=pk)
    if request.method == 'POST':
        log_activity(request.user, 'DELETE', 'PettyCash', f'{pc.supervisor.username} ₹{pc.amount}')
        pc.delete()
        messages.success(request, 'Petty cash entry deleted.')
    return redirect('petty_cash_list')


@login_required
def material_stock(request):
    if request.user.is_admin_role and not request.user.is_superadmin_role and not request.user.can_manage_finance:
        messages.warning(request, 'Access denied: You do not have permission for this module.')
        return redirect('odoo_apps')

    project_id = request.GET.get('project', '')
    projects = Project.objects.all()
    challans = Challan.objects.select_related('project')
    progress_qs = WorkProgress.objects.select_related('project')
    if project_id:
        challans = challans.filter(project_id=project_id)
        progress_qs = progress_qs.filter(project_id=project_id)

    # Project-wise Cement Stock (Bags): Inward from Challan vs Consumed in WorkProgress
    cement_in_by_proj = {}
    for c in challans.filter(Q(material_category='CEMENT') | Q(material_item__icontains='cement')):
        m = re.match(r'\s*(\d+(?:\.\d+)?)', c.quantity_unit or '')
        qty = Decimal(m.group(1)) if m else Decimal('0')
        pid = c.project_id or 0
        cement_in_by_proj[pid] = cement_in_by_proj.get(pid, Decimal('0')) + qty

    cement_used_by_proj = dict(
        progress_qs.values_list('project_id').annotate(total=Sum('cement_bags'))
    )

    proj_stock_rows = []
    tot_in = Decimal('0')
    tot_used = Decimal('0')
    scoped_projects = projects.filter(pk=project_id) if project_id else projects
    for p in scoped_projects:
        inward = cement_in_by_proj.get(p.id, Decimal('0'))
        used = Decimal(str(cement_used_by_proj.get(p.id) or 0))
        bal = inward - used
        proj_stock_rows.append({'project': p, 'inward': inward, 'used': used, 'balance': bal})
        tot_in += inward
        tot_used += used

    cat_summary = (
        challans.values('material_category')
        .annotate(count=Count('id'), total_value=Sum('amount'))
        .order_by('-total_value')
    )
    cat_labels = dict(Challan.MATERIAL_CATEGORIES)
    cat_rows = [
        {
            'category': cat_labels.get(r['material_category'], r['material_category']),
            'count': r['count'],
            'total_value': r['total_value'] or Decimal('0.00'),
        }
        for r in cat_summary
    ]

    return render(request, 'finance/material_stock.html', {
        'projects': projects,
        'project_id': project_id,
        'proj_stock_rows': proj_stock_rows,
        'cat_rows': cat_rows,
        'tot_in': tot_in,
        'tot_used': tot_used,
        'tot_balance': tot_in - tot_used,
    })
