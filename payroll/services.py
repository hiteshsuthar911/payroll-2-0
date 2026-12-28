from decimal import Decimal
from django.db.models import Sum

from attendance.models import Attendance
from finance.models import Advance
from labour.models import Labour
from .models import WageTransfer


def get_monthly_wage_summary(month: int, year: int, supervisor=None):
    """Compute attendance & wage totals per active labour for a given month/year."""
    labours = Labour.objects.filter(is_active=True).select_related('assigned_supervisor')
    if supervisor is not None:
        labours = labours.filter(assigned_supervisor=supervisor)

    attendances = (
        Attendance.objects.filter(date__month=month, date__year=year, labour__in=labours)
        .select_related('labour')
    )
    att_by_labour = {}
    for att in attendances:
        att_by_labour.setdefault(att.labour_id, []).append(att)

    transfers = (
        WageTransfer.objects.filter(
            for_month=month,
            for_year=year,
            status=WageTransfer.STATUS_COMPLETED,
            labour__in=labours,
        )
        .values('labour_id')
        .annotate(total_paid=Sum('amount'))
    )
    paid_by_labour = {row['labour_id']: row['total_paid'] or Decimal('0.00') for row in transfers}

    advances_qs = (
        Advance.objects.filter(
            advance_date__month=month,
            advance_date__year=year,
            labour__in=labours,
        )
        .values('labour_id')
        .annotate(total_adv=Sum('amount'))
    )
    adv_by_labour = {row['labour_id']: row['total_adv'] or Decimal('0.00') for row in advances_qs}

    rows = []
    total_gross = Decimal('0.00')
    total_paid = Decimal('0.00')
    total_advances = Decimal('0.00')
    total_balance = Decimal('0.00')
    total_days = Decimal('0.0')

    for labour in labours:
        items = att_by_labour.get(labour.id, [])
        full_days = sum(1 for a in items if a.status == Attendance.STATUS_PRESENT)
        half_days = sum(1 for a in items if a.status == Attendance.STATUS_HALF)
        one_half_days = sum(1 for a in items if a.status == Attendance.STATUS_ONE_HALF)
        absent_days = sum(1 for a in items if a.status == Attendance.STATUS_ABSENT)
        effective_days = Decimal(full_days) + Decimal(half_days) * Decimal('0.5') + Decimal(one_half_days) * Decimal('1.5')
        overtime_hours = sum((a.overtime_hours or Decimal('0.0')) for a in items)
        gross_wage = sum((a.wage_earned for a in items), Decimal('0.00'))
        paid = paid_by_labour.get(labour.id, Decimal('0.00'))
        advances = adv_by_labour.get(labour.id, Decimal('0.00'))
        balance = gross_wage - paid - advances

        rows.append({
            'labour': labour,
            'full_days': full_days,
            'half_days': half_days,
            'absent_days': absent_days,
            'effective_days': effective_days,
            'overtime_hours': overtime_hours,
            'gross_wage': gross_wage,
            'paid': paid,
            'advances': advances,
            'balance': balance,
        })

        total_gross += gross_wage
        total_paid += paid
        total_advances += advances
        total_balance += balance
        total_days += effective_days

    totals = {
        'total_gross': total_gross,
        'total_paid': total_paid,
        'total_advances': total_advances,
        'total_balance': total_balance,
        'total_days': total_days,
        'labour_count': len(rows),
    }
    return rows, totals
