import calendar
import csv
import json
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import module_required, supervisor_required
from finance.models import Challan, Expense
from labour.models import Labour

from .forms import WageTransferForm
from .models import WageTransfer
from .services import get_monthly_wage_summary


def _parse_month_year(request):
    today = timezone.localdate()
    month_year = request.GET.get('month_year', '').strip()
    if month_year and '-' in month_year:
        try:
            yr, mo = map(int, month_year.split('-', 1))
            if 1 <= mo <= 12:
                return mo, yr, calendar.month_name[mo]
        except ValueError:
            pass
    try:
        month = int(request.GET.get('month', today.month))
        year = int(request.GET.get('year', today.year))
        if not 1 <= month <= 12:
            month = today.month
    except (TypeError, ValueError):
        month, year = today.month, today.year
    return month, year, calendar.month_name[month]


@module_required('can_manage_payroll')
def bank_upi_transfers(request):
    month, year, month_name = _parse_month_year(request)

    if request.method == 'POST':
        form = WageTransferForm(request.POST)
        if form.is_valid():
            transfer = form.save(commit=False)
            transfer.transferred_by = request.user
            transfer.save()
            messages.success(
                request,
                f'Recorded {transfer.get_payment_method_display()} of ₹{transfer.amount} to {transfer.labour.full_name}.',
            )
            return redirect(f"{request.path}?month={transfer.for_month}&year={transfer.for_year}")
    else:
        form = WageTransferForm(initial={'for_month': month, 'for_year': year})

    rows, totals = get_monthly_wage_summary(month, year)
    labour_info_map = {}
    for r in rows:
        l = r['labour']
        labour_info_map[str(l.id)] = {
            'full_name': l.full_name,
            'preference': l.payment_preference,
            'preference_label': l.get_payment_preference_display(),
            'upi_id': l.upi_id or '-',
            'upi_app': l.get_upi_app_display() if l.upi_app else '-',
            'account_holder': l.account_holder_name or '-',
            'bank_name': l.bank_name or '-',
            'branch_name': l.branch_name or '-',
            'account_number': l.account_number or '-',
            'ifsc_code': l.ifsc_code or '-',
            'balance': str(r['balance']),
        }

    return render(request, 'payroll/bank_upi_transfers.html', {
        'rows': rows,
        'totals': totals,
        'month': month,
        'year': year,
        'month_name': month_name,
        'month_str': f'{year:04d}-{month:02d}',
        'form': form,
        'months': [(i, calendar.month_name[i]) for i in range(1, 13)],
        'labour_info_json': json.dumps(labour_info_map),
    })


@module_required('can_manage_payroll')
def transfer_history(request):
    method = request.GET.get('method', '')
    month_str = request.GET.get('month', '').strip()
    q = request.GET.get('q', '').strip()
    transfers = WageTransfer.objects.select_related('labour', 'transferred_by')

    if method in (WageTransfer.METHOD_BANK, WageTransfer.METHOD_UPI):
        transfers = transfers.filter(payment_method=method)
    if month_str and '-' in month_str:
        try:
            yr, mo = map(int, month_str.split('-', 1))
            transfers = transfers.filter(for_year=yr, for_month=mo)
        except ValueError:
            pass
    if q:
        transfers = transfers.filter(
            Q(labour__full_name__icontains=q) | Q(reference_number__icontains=q)
        )

    if request.GET.get('export') == 'csv':
        resp = HttpResponse(content_type='text/csv')
        resp['Content-Disposition'] = 'attachment; filename="transfer_history.csv"'
        writer = csv.writer(resp)
        writer.writerow(['Transfer Date', 'Labour', 'Month', 'Year', 'Payment Mode', 'Reference', 'Amount', 'Status', 'Note'])
        for t in transfers:
            writer.writerow([t.transfer_date, t.labour.full_name, t.for_month, t.for_year, t.get_payment_method_display(), t.reference_number, t.amount, t.status, t.notes])
        return resp

    total_amount = transfers.filter(status=WageTransfer.STATUS_COMPLETED).aggregate(
        total=Sum('amount')
    )['total'] or Decimal('0.00')

    return render(request, 'payroll/transfer_history.html', {
        'transfers': transfers,
        'total_amount': total_amount,
        'method': method,
        'month_str': month_str,
        'q': q,
    })


@module_required('can_manage_payroll')
def transfer_edit(request, pk):
    transfer = get_object_or_404(WageTransfer, pk=pk)
    if request.method == 'POST':
        form = WageTransferForm(request.POST, instance=transfer)
        if form.is_valid():
            form.save()
            messages.success(request, f'Transfer to {transfer.labour.full_name} updated.')
            return redirect('transfer_history')
    else:
        form = WageTransferForm(instance=transfer)
    return render(request, 'payroll/transfer_edit.html', {
        'form': form,
        'transfer': transfer,
    })


@module_required('can_manage_payroll')
def transfer_delete(request, pk):
    transfer = get_object_or_404(WageTransfer, pk=pk)
    if request.method == 'POST':
        transfer.delete()
        messages.success(request, 'Transfer record deleted.')
    return redirect('transfer_history')


@module_required('can_manage_payroll')
def transfer_receipt(request, pk):
    transfer = get_object_or_404(WageTransfer.objects.select_related('labour', 'transferred_by'), pk=pk)
    return render(request, 'payroll/transfer_receipt.html', {'transfer': transfer})


@supervisor_required
def wage_report(request):
    month, year, month_name = _parse_month_year(request)
    supervisor = request.user if request.user.assigned_labours.exists() else None
    rows, totals = get_monthly_wage_summary(month, year, supervisor=supervisor)

    if request.GET.get('export') == 'csv':
        resp = HttpResponse(content_type='text/csv')
        resp['Content-Disposition'] = f'attachment; filename="monthly_summary_{year}_{month:02d}.csv"'
        writer = csv.writer(resp)
        writer.writerow(['Labour', 'Type', 'Effective Days', 'OT Hours', 'Gross Wage', 'Transfers Paid', 'Advances', 'Balance Payable'])
        for r in rows:
            writer.writerow([r['labour'].full_name, r['labour'].trade_role, r['effective_days'], r['overtime_hours'], r['gross_wage'], r['paid'], r['advances'], r['balance']])
        return resp

    if request.GET.get('export') == 'bank_csv':
        resp = HttpResponse(content_type='text/csv')
        resp['Content-Disposition'] = f'attachment; filename="bank_bulk_payout_{year}_{month:02d}.csv"'
        writer = csv.writer(resp)
        writer.writerow(['Beneficiary Name', 'Labour Name', 'Account Number', 'IFSC Code', 'Bank Name', 'UPI ID', 'Mode', 'Net Payable (INR)', 'Mobile No', 'Period'])
        for r in rows:
            if r['balance'] > 0:
                l = r['labour']
                writer.writerow([
                    l.account_holder_name or l.full_name,
                    l.full_name,
                    l.account_number,
                    l.ifsc_code,
                    l.bank_name,
                    l.upi_id,
                    l.get_payment_preference_display(),
                    r['balance'],
                    l.phone,
                    f'{month_name} {year}',
                ])
        return resp

    return render(request, 'payroll/wage_report.html', {
        'rows': rows,
        'totals': totals,
        'month': month,
        'year': year,
        'month_name': month_name,
        'month_str': f'{year:04d}-{month:02d}',
        'months': [(i, calendar.month_name[i]) for i in range(1, 13)],
    })


@login_required
def monthly_summary(request):
    month, year, month_name = _parse_month_year(request)
    supervisor = None
    if not request.user.is_admin_role and request.user.assigned_labours.exists():
        supervisor = request.user

    rows, totals = get_monthly_wage_summary(month, year, supervisor=supervisor)

    if request.GET.get('export') == 'csv':
        resp = HttpResponse(content_type='text/csv')
        resp['Content-Disposition'] = f'attachment; filename="monthly_summary_{year}_{month:02d}.csv"'
        writer = csv.writer(resp)
        writer.writerow(['Labour', 'Type', 'Effective Days', 'OT Hours', 'Gross Wage', 'Transfers Paid', 'Advances', 'Balance Payable'])
        for r in rows:
            writer.writerow([r['labour'].full_name, r['labour'].trade_role, r['effective_days'], r['overtime_hours'], r['gross_wage'], r['paid'], r['advances'], r['balance']])
        return resp

    if request.GET.get('export') == 'bank_csv':
        resp = HttpResponse(content_type='text/csv')
        resp['Content-Disposition'] = f'attachment; filename="bank_bulk_payout_{year}_{month:02d}.csv"'
        writer = csv.writer(resp)
        writer.writerow(['Beneficiary Name', 'Labour Name', 'Account Number', 'IFSC Code', 'Bank Name', 'UPI ID', 'Mode', 'Net Payable (INR)', 'Mobile No', 'Period'])
        for r in rows:
            if r['balance'] > 0:
                l = r['labour']
                writer.writerow([
                    l.account_holder_name or l.full_name,
                    l.full_name,
                    l.account_number,
                    l.ifsc_code,
                    l.bank_name,
                    l.upi_id,
                    l.get_payment_preference_display(),
                    r['balance'],
                    l.phone,
                    f'{month_name} {year}',
                ])
        return resp

    monthly_expenses = Decimal('0.00')
    monthly_challans = Decimal('0.00')
    if request.user.is_admin_role:
        monthly_expenses = (
            Expense.objects.filter(expense_date__month=month, expense_date__year=year)
            .aggregate(total=Sum('amount'))['total']
            or Decimal('0.00')
        )
        monthly_challans = (
            Challan.objects.filter(challan_date__month=month, challan_date__year=year)
            .aggregate(total=Sum('amount'))['total']
            or Decimal('0.00')
        )

    return render(request, 'payroll/monthly_summary.html', {
        'rows': rows,
        'totals': totals,
        'monthly_expenses': monthly_expenses,
        'monthly_challans': monthly_challans,
        'month': month,
        'year': year,
        'month_name': month_name,
        'month_str': f'{year:04d}-{month:02d}',
        'months': [(i, calendar.month_name[i]) for i in range(1, 13)],
    })
