import calendar
from datetime import date
from decimal import Decimal, InvalidOperation
from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import supervisor_required
from accounts.models import is_month_locked, log_activity
from finance.models import Advance
from labour.models import Labour
from projects.models import Project
from .models import Attendance, ScannedAttendanceCard


def _supervisor_labours(user):
    labours = Labour.objects.filter(is_active=True)
    if user.assigned_labours.exists():
        labours = labours.filter(assigned_supervisor=user)
    return labours


@supervisor_required
def daily_attendance(request):
    today = timezone.localdate()
    date_str = request.GET.get('date') or request.POST.get('date')
    if date_str:
        try:
            selected_date = date.fromisoformat(date_str)
        except ValueError:
            selected_date = today
    else:
        selected_date = today

    labours = _supervisor_labours(request.user)

    if request.method == 'POST':
        if is_month_locked(selected_date.month, selected_date.year):
            messages.error(request, f'{selected_date.strftime("%B %Y")} is locked by Admin. Attendance cannot be edited.')
            return redirect(f"{request.path}?date={selected_date.isoformat()}")
        valid_statuses = {
            Attendance.STATUS_PRESENT,
            Attendance.STATUS_HALF,
            Attendance.STATUS_ONE_HALF,
            Attendance.STATUS_ABSENT,
        }
        saved_count = 0
        for labour in labours:
            status = request.POST.get(f'status_{labour.id}')
            if status not in valid_statuses:
                continue
            ot_raw = request.POST.get(f'ot_{labour.id}', '0')
            try:
                ot_hours = max(Decimal('0.0'), Decimal(ot_raw))
            except (InvalidOperation, TypeError):
                ot_hours = Decimal('0.0')
            remarks = request.POST.get(f'note_{labour.id}', '').strip()[:200]
            proj_id = request.POST.get(f'project_{labour.id}') or None
            if proj_id:
                proj_obj = Project.objects.filter(pk=proj_id).first()
            else:
                proj_obj = None
            Attendance.objects.update_or_create(
                labour=labour,
                date=selected_date,
                defaults={
                    'project': proj_obj,
                    'status': status,
                    'overtime_hours': ot_hours,
                    'remarks': remarks,
                    'marked_by': request.user,
                },
            )
            saved_count += 1
        messages.success(request, f'Saved hajzri records for {saved_count} labours on {selected_date.strftime("%d/%m/%Y")}.')
        return redirect(f"{request.path}?date={selected_date.isoformat()}")

    existing = {
        att.labour_id: att
        for att in Attendance.objects.filter(date=selected_date, labour__in=labours)
    }

    rows = []
    for idx, labour in enumerate(labours, start=1):
        att = existing.get(labour.id)
        hourly_rate = (labour.daily_wage / Decimal('12')).quantize(Decimal('0.01'))
        eight_hr_wage = (labour.daily_wage * Decimal('8') / Decimal('12')).quantize(Decimal('0.01'))
        rows.append({
            'sr': idx,
            'labour': labour,
            'attendance': att,
            'hourly_rate': hourly_rate,
            'eight_hr_wage': eight_hr_wage,
        })

    return render(request, 'attendance/daily_attendance.html', {
        'selected_date': selected_date,
        'rows': rows,
        'projects': Project.objects.filter(status=Project.STATUS_ACTIVE),
        'month_locked': is_month_locked(selected_date.month, selected_date.year),
    })


@supervisor_required
def mark_attendance(request, labour_id):
    if request.method != 'POST':
        return redirect('daily_attendance')

    labour = get_object_or_404(_supervisor_labours(request.user), pk=labour_id)
    date_str = request.POST.get('date')
    try:
        selected_date = date.fromisoformat(date_str) if date_str else timezone.localdate()
    except ValueError:
        selected_date = timezone.localdate()

    if is_month_locked(selected_date.month, selected_date.year):
        messages.error(request, f'{selected_date.strftime("%B %Y")} is locked by Admin.')
        return redirect(f"/supervisor/attendance/?date={selected_date.isoformat()}")

    status = request.POST.get('status', Attendance.STATUS_PRESENT)
    if status not in (Attendance.STATUS_PRESENT, Attendance.STATUS_HALF, Attendance.STATUS_ONE_HALF, Attendance.STATUS_ABSENT):
        status = Attendance.STATUS_PRESENT

    ot_raw = request.POST.get('overtime_hours', '0')
    try:
        overtime_hours = max(Decimal('0.0'), Decimal(ot_raw))
    except (InvalidOperation, TypeError):
        overtime_hours = Decimal('0.0')

    att, _ = Attendance.objects.update_or_create(
        labour=labour,
        date=selected_date,
        defaults={
            'status': status,
            'overtime_hours': overtime_hours,
            'marked_by': request.user,
        },
    )

    if request.headers.get('HX-Request'):
        return render(request, 'attendance/partials/attendance_row.html', {
            'row': {'labour': labour, 'attendance': att},
            'selected_date': selected_date,
        })

    messages.success(request, f'Marked {labour.full_name} as {att.get_status_display()}.')
    return redirect(f"{request.path.rsplit('mark/', 1)[0]}?date={selected_date.isoformat()}")


@supervisor_required
def delete_attendance(request, labour_id):
    if request.method != 'POST':
        return redirect('daily_attendance')

    labour = get_object_or_404(_supervisor_labours(request.user), pk=labour_id)
    date_str = request.POST.get('date')
    try:
        selected_date = date.fromisoformat(date_str) if date_str else timezone.localdate()
    except ValueError:
        selected_date = timezone.localdate()

    if is_month_locked(selected_date.month, selected_date.year):
        messages.error(request, f'{selected_date.strftime("%B %Y")} is locked by Admin.')
        return redirect(f"/supervisor/attendance/?date={selected_date.isoformat()}")

    Attendance.objects.filter(labour=labour, date=selected_date).delete()

    if request.headers.get('HX-Request'):
        return render(request, 'attendance/partials/attendance_row.html', {
            'row': {'labour': labour, 'attendance': None},
            'selected_date': selected_date,
        })

    messages.success(request, f'Cleared attendance for {labour.full_name} on {selected_date}.')
    return redirect(f"/supervisor/attendance/?date={selected_date.isoformat()}")


@supervisor_required
def scan_attendance(request):
    if request.method != 'POST':
        return redirect('daily_attendance')

    raw_code = request.POST.get('barcode', '').strip().upper()
    date_str = request.POST.get('date')
    try:
        selected_date = date.fromisoformat(date_str) if date_str else timezone.localdate()
    except ValueError:
        selected_date = timezone.localdate()

    if is_month_locked(selected_date.month, selected_date.year):
        messages.error(request, f'{selected_date.strftime("%B %Y")} is locked by Admin.')
        return redirect(f"/supervisor/attendance/?date={selected_date.isoformat()}")

    status = request.POST.get('status', Attendance.STATUS_PRESENT)
    if status not in (Attendance.STATUS_PRESENT, Attendance.STATUS_HALF, Attendance.STATUS_ONE_HALF, Attendance.STATUS_ABSENT):
        status = Attendance.STATUS_PRESENT

    labour_id = None
    if raw_code.startswith('PAT-'):
        num_part = raw_code[4:].lstrip('0') or '0'
        if num_part.isdigit():
            labour_id = int(num_part)
    elif raw_code.isdigit():
        labour_id = int(raw_code)

    labours = _supervisor_labours(request.user)
    labour = labours.filter(pk=labour_id).first() if labour_id else None

    if not labour:
        messages.error(request, f'No active worker found for barcode "{raw_code}".')
    else:
        att, _ = Attendance.objects.update_or_create(
            labour=labour,
            date=selected_date,
            defaults={'status': status, 'marked_by': request.user},
        )
        messages.success(
            request,
            f'Scanned {raw_code}: Marked {labour.full_name} as {att.get_status_display()} for {selected_date}.',
        )

    return redirect(f"/supervisor/attendance/?date={selected_date.isoformat()}")


@supervisor_required
def mark_all_present(request):
    if request.method == 'POST':
        date_str = request.POST.get('date')
        try:
            selected_date = date.fromisoformat(date_str) if date_str else timezone.localdate()
        except ValueError:
            selected_date = timezone.localdate()

        if is_month_locked(selected_date.month, selected_date.year):
            messages.error(request, f'{selected_date.strftime("%B %Y")} is locked by Admin.')
            return redirect(f"/supervisor/attendance/?date={selected_date.isoformat()}")

        labours = _supervisor_labours(request.user)
        existing_ids = set(
            Attendance.objects.filter(date=selected_date, labour__in=labours)
            .values_list('labour_id', flat=True)
        )
        to_add = [
            Attendance(labour=l, date=selected_date, status=Attendance.STATUS_PRESENT, marked_by=request.user)
            for l in labours if l.id not in existing_ids
        ]
        if to_add:
            Attendance.objects.bulk_create(to_add)
        messages.success(request, f'Marked unmarked labours as Present for {selected_date}.')
        return redirect(f"/supervisor/attendance/?date={selected_date.isoformat()}")
    return redirect('daily_attendance')


@supervisor_required
def attendance_sheet(request):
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
        try:
            month = int(request.GET.get('month', today.month))
            year = int(request.GET.get('year', today.year))
            if not 1 <= month <= 12:
                month = today.month
        except (TypeError, ValueError):
            month, year = today.month, today.year

    days_in_month = calendar.monthrange(year, month)[1]
    day_headers = [
        {'num': d, 'weekday': date(year, month, d).strftime('%a')}
        for d in range(1, days_in_month + 1)
    ]

    labours = list(_supervisor_labours(request.user))
    attendances = Attendance.objects.filter(
        date__month=month, date__year=year, labour__in=labours
    ).select_related('labour')
    att_map = {(a.labour_id, a.date.day): a for a in attendances}

    sheet_rows = []
    for labour in labours:
        day_cells = []
        full_count = 0
        half_count = 0
        one_half_count = 0
        total_days = Decimal('0.0')
        total_hours = Decimal('0.0')
        total_wage = Decimal('0.00')
        for d_info in day_headers:
            d = d_info['num']
            att = att_map.get((labour.id, d))
            if att:
                if att.status == Attendance.STATUS_PRESENT:
                    code = 'P'
                    full_count += 1
                elif att.status == Attendance.STATUS_HALF:
                    code = 'H'
                    half_count += 1
                elif att.status == Attendance.STATUS_ONE_HALF:
                    code = '1.5'
                    one_half_count += 1
                else:
                    code = 'A'
                total_days += att.day_weight
                total_hours += att.total_hours
                total_wage += att.wage_earned
            else:
                code = '-'
            day_cells.append(code)

        sheet_rows.append({
            'labour': labour,
            'day_cells': day_cells,
            'full_count': full_count,
            'half_count': half_count,
            'one_half_count': one_half_count,
            'total_days': total_days,
            'total_hours': total_hours,
            'total_wage': total_wage,
        })

    return render(request, 'attendance/attendance_sheet.html', {
        'month': month,
        'year': year,
        'month_name': calendar.month_name[month],
        'month_str': f'{year:04d}-{month:02d}',
        'months': [(i, calendar.month_name[i]) for i in range(1, 13)],
        'day_headers': day_headers,
        'sheet_rows': sheet_rows,
    })


@supervisor_required
def workman_attendance_card(request, labour_id):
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
        try:
            month = int(request.GET.get('month', today.month))
            year = int(request.GET.get('year', today.year))
            if not 1 <= month <= 12:
                month = today.month
        except (TypeError, ValueError):
            month, year = today.month, today.year

    labour = get_object_or_404(_supervisor_labours(request.user), pk=labour_id)
    days_in_month = calendar.monthrange(year, month)[1]

    attendances = Attendance.objects.filter(date__month=month, date__year=year, labour=labour)
    att_by_day = {a.date.day: a for a in attendances}

    advances = Advance.objects.filter(advance_date__month=month, advance_date__year=year, labour=labour)
    adv_by_day = {}
    total_advance = Decimal('0.00')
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

    left_days = day_rows[:16]
    right_days = day_rows[16:]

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
        'present_days': present_days,
        'rate_8h': rate_8h,
        'rate_rs': rate_rs,
        'rate_p': rate_p,
        'total_rs': total_rs,
        'total_p': total_p,
        'total_advance': total_advance,
        'bal_rs': bal_rs,
        'bal_p': bal_p,
        'left_days': left_days,
        'right_days': right_days,
        'saved_cards': saved_cards,
    })


@supervisor_required
def delete_scanned_card(request, pk):
    card = get_object_or_404(ScannedAttendanceCard, pk=pk)
    labour_id = card.labour_id
    month_str = f'{card.year:04d}-{card.month:02d}'
    if request.method == 'POST':
        card.delete()
        messages.success(request, 'Uploaded card photo deleted.')
    return redirect(f'/supervisor/attendance-sheet/card/{labour_id}/?month_year={month_str}')
