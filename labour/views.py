import calendar
import csv
import json
from decimal import Decimal
from django.contrib import messages
from django.db.models import Q, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import module_required
from attendance.models import Attendance, ScannedAttendanceCard
from finance.models import Advance
from .forms import LabourForm
from .models import Labour


@module_required('can_manage_labour')
def labour_list(request):
    q = request.GET.get('q', '').strip()
    status = request.GET.get('status', 'active')
    work_category = request.GET.get('work_category', '').strip()
    labours = Labour.objects.select_related('assigned_supervisor')

    if status == 'active':
        labours = labours.filter(is_active=True)
    elif status == 'inactive':
        labours = labours.filter(is_active=False)

    if work_category:
        labours = labours.filter(work_category=work_category)

    if q:
        labours = labours.filter(
            Q(full_name__icontains=q) | Q(phone__icontains=q) | Q(trade_role__icontains=q) | Q(work_category__icontains=q)
        )

    if request.GET.get('export') == 'csv':
        resp = HttpResponse(content_type='text/csv')
        resp['Content-Disposition'] = 'attachment; filename="registered_labours.csv"'
        writer = csv.writer(resp)
        writer.writerow(['Card No', 'Full Name', 'Type', 'Work Category', 'Mobile', '12 Hr Wage', 'Payment Mode', 'UPI ID', 'Bank Name', 'Account No', 'IFSC', 'Status'])
        for l in labours:
            writer.writerow([
                f'PAT-{l.id:04d}', l.full_name, l.trade_role, l.get_work_category_display(), l.phone, l.daily_wage,
                l.get_payment_preference_display(), l.upi_id, l.bank_name, l.account_number, l.ifsc_code,
                'Active' if l.is_active else 'Inactive',
            ])
        return resp

    return render(request, 'labour/labour_list.html', {
        'labours': labours,
        'q': q,
        'status': status,
        'work_category': work_category,
        'work_categories': Labour.WORK_CATEGORY_CHOICES,
    })


@module_required('can_manage_labour')
def labour_create(request):
    if request.method == 'POST':
        form = LabourForm(request.POST, request.FILES)
        if form.is_valid():
            labour = form.save()
            messages.success(request, f'Labour "{labour.full_name}" registered successfully.')
            return redirect('labour_list')
    else:
        form = LabourForm()

    return render(request, 'labour/labour_form.html', {
        'form': form,
        'title': 'Add New Labour',
    })


@module_required('can_manage_labour')
def labour_edit(request, pk):
    labour = get_object_or_404(Labour, pk=pk)
    if request.method == 'POST':
        form = LabourForm(request.POST, request.FILES, instance=labour)
        if form.is_valid():
            form.save()
            messages.success(request, f'Updated "{labour.full_name}".')
            return redirect('labour_list')
    else:
        form = LabourForm(instance=labour)

    return render(request, 'labour/labour_form.html', {
        'form': form,
        'title': f'Edit Labour: {labour.full_name}',
        'labour': labour,
    })


@module_required('can_manage_labour')
def labour_toggle_active(request, pk):
    labour = get_object_or_404(Labour, pk=pk)
    if request.method == 'POST':
        labour.is_active = not labour.is_active
        labour.save(update_fields=['is_active'])
        state = 'activated' if labour.is_active else 'deactivated'
        messages.success(request, f'"{labour.full_name}" {state}.')
    return redirect('labour_list')


@module_required('can_manage_labour')
def labour_delete(request, pk):
    labour = get_object_or_404(Labour, pk=pk)
    if request.method == 'POST':
        name = labour.full_name
        labour.delete()
        messages.success(request, f'Labour "{name}" deleted.')
    return redirect('labour_list')


@module_required('can_manage_labour')
def labour_id_card(request, pk):
    labour = get_object_or_404(Labour.objects.select_related('assigned_supervisor'), pk=pk)
    return render(request, 'labour/labour_id_card.html', {'labour': labour})


@module_required('can_manage_labour')
def labour_profile(request, pk):
    from payroll.models import WageTransfer
    labour = get_object_or_404(Labour.objects.select_related('assigned_supervisor'), pk=pk)
    attendances = Attendance.objects.filter(labour=labour).select_related('project').order_by('-date')
    advances = Advance.objects.filter(labour=labour).order_by('-advance_date')
    transfers = WageTransfer.objects.filter(labour=labour).order_by('-transfer_date')

    total_days = sum((a.day_weight for a in attendances), Decimal('0.0'))
    total_gross = sum((a.wage_earned for a in attendances), Decimal('0.00'))
    total_advances = advances.aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    total_transfers = transfers.filter(status=WageTransfer.STATUS_COMPLETED).aggregate(total=Sum('amount'))['total'] or Decimal('0.00')
    net_balance = total_gross - total_advances - total_transfers

    site_breakdown = {}
    for a in attendances:
        sname = a.project.name if a.project else 'General / Unassigned'
        if sname not in site_breakdown:
            site_breakdown[sname] = {'days': Decimal('0.0'), 'wage': Decimal('0.00')}
        site_breakdown[sname]['days'] += a.day_weight
        site_breakdown[sname]['wage'] += a.wage_earned

    return render(request, 'labour/labour_profile.html', {
        'labour': labour,
        'attendances': attendances[:30],
        'advances': advances[:20],
        'transfers': transfers[:20],
        'total_days': total_days,
        'total_gross': total_gross,
        'total_advances': total_advances,
        'total_transfers': total_transfers,
        'net_balance': net_balance,
        'site_breakdown': site_breakdown,
    })


@module_required('can_manage_labour')
def labour_cards(request):
    q = request.GET.get('q', '').strip()
    trade = request.GET.get('trade', '').strip()
    labours = Labour.objects.filter(is_active=True).select_related('assigned_supervisor')
    if q:
        labours = labours.filter(Q(full_name__icontains=q) | Q(phone__icontains=q))
    if trade in (Labour.ROLE_MISTRY, Labour.ROLE_HELPER):
        labours = labours.filter(trade_role=trade)
    return render(request, 'labour/labour_cards.html', {
        'labours': labours,
        'q': q,
        'trade': trade,
    })


@module_required('can_manage_labour')
def admin_attendance_cards(request):
    today = timezone.localdate()
    month_year = request.GET.get('month_year', '').strip()
    if month_year and '-' in month_year:
        try:
            year, month = map(int, month_year.split('-', 1))
            if not 1 <= month <= 12:
                month = today.month
        except ValueError:
            month, year = today.month, today.year
    else:
        month, year = today.month, today.year

    labours = Labour.objects.filter(is_active=True).select_related('assigned_supervisor')
    labour_data = []
    for l in labours:
        rate_8h = (l.daily_wage * Decimal('8') / Decimal('12')).quantize(Decimal('0.01'))
        labour_data.append({
            'id': l.id,
            'card_no': f'PAT-{l.id:04d}',
            'name': l.full_name.upper(),
            'category': l.trade_role,
            'phone': l.phone or '-',
            'wage_12h': str(l.daily_wage),
            'wage_8h': str(rate_8h),
        })

    days_in_month = calendar.monthrange(year, month)[1]
    return render(request, 'labour/attendance_cards.html', {
        'labours': labours,
        'labour_json': json.dumps(labour_data),
        'month': month,
        'year': year,
        'month_name': calendar.month_name[month],
        'month_str': f'{year:04d}-{month:02d}',
        'left_days': list(range(1, 17)),
        'right_days': list(range(17, days_in_month + 1)),
    })


@module_required('can_manage_labour')
def admin_workman_card_view(request, pk):
    today = timezone.localdate()
    month_year = request.GET.get('month_year', '').strip()
    if month_year and '-' in month_year:
        try:
            year, month = map(int, month_year.split('-', 1))
            if not 1 <= month <= 12:
                month = today.month
        except ValueError:
            month, year = today.month, today.year
    else:
        month, year = today.month, today.year

    is_blank = request.GET.get('blank') == '1'
    labour = get_object_or_404(Labour.objects.select_related('assigned_supervisor'), pk=pk)
    days_in_month = calendar.monthrange(year, month)[1]

    att_by_day = {}
    adv_by_day = {}
    total_advance = Decimal('0.00')
    if not is_blank:
        attendances = Attendance.objects.filter(date__month=month, date__year=year, labour=labour)
        att_by_day = {a.date.day: a for a in attendances}
        advances = Advance.objects.filter(advance_date__month=month, advance_date__year=year, labour=labour)
        for adv in advances:
            adv_by_day[adv.advance_date.day] = adv_by_day.get(adv.advance_date.day, Decimal('0.00')) + adv.amount
            total_advance += adv.amount

    present_days = Decimal('0.0')
    total_amt = Decimal('0.00')
    day_rows = []
    for d in range(1, days_in_month + 1):
        att = att_by_day.get(d)
        code, rem = '', ''
        if att:
            present_days += att.day_weight
            total_amt += att.wage_earned
            if att.status == Attendance.STATUS_PRESENT:
                code = 'P'
            elif att.status == Attendance.STATUS_HALF:
                code = 'H'
            elif att.status == Attendance.STATUS_ONE_HALF:
                code = '1.5'
            else:
                code = 'A'
            rem_parts = []
            if att.status == Attendance.STATUS_ONE_HALF:
                rem_parts.append('OT 4h')
            if att.overtime_hours and att.overtime_hours > 0:
                rem_parts.append(f'OT {att.overtime_hours}h')
            if att.remarks:
                rem_parts.append(att.remarks)
            rem = ' | '.join(rem_parts)

        adv_amt = adv_by_day.get(d)
        day_rows.append({
            'day': d,
            'code': code,
            'advance': adv_amt if adv_amt else '',
            'remarks': rem,
        })

    rate_8h = (labour.daily_wage * Decimal('8') / Decimal('12')).quantize(Decimal('0.01'))
    bal_payable = total_amt - total_advance

    def split_rs_p(val):
        val = val.quantize(Decimal('0.01'))
        rs, p = str(val).split('.')
        return rs, p

    rate_rs, rate_p = split_rs_p(rate_8h)
    total_rs, total_p = split_rs_p(total_amt)
    bal_rs, bal_p = split_rs_p(bal_payable)
    saved_cards = ScannedAttendanceCard.objects.filter(labour=labour, month=month, year=year)

    return render(request, 'attendance/workman_attendance_card.html', {
        'labour': labour,
        'month': month,
        'year': year,
        'month_name': calendar.month_name[month],
        'month_str': f'{year:04d}-{month:02d}',
        'days_in_month': days_in_month,
        'present_days': '' if is_blank else present_days,
        'rate_8h': rate_8h,
        'rate_rs': rate_rs,
        'rate_p': rate_p,
        'total_rs': '' if is_blank else total_rs,
        'total_p': '' if is_blank else total_p,
        'total_advance': '' if is_blank else total_advance,
        'bal_rs': '' if is_blank else bal_rs,
        'bal_p': '' if is_blank else bal_p,
        'left_days': day_rows[:16],
        'right_days': day_rows[16:],
        'saved_cards': saved_cards,
        'is_admin_portal': True,
        'is_blank': is_blank,
    })
