import base64
import json
import re
import urllib.request
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone

from attendance.models import Attendance
from finance.models import Advance, Challan, Expense
from labour.models import Labour
from payroll.models import WageTransfer


def _fetch_json(url: str):
    with urllib.request.urlopen(url, timeout=30) as resp:
        return json.loads(resp.read().decode('utf-8'))


def _parse_date(val, fallback=None):
    if not val:
        return fallback or timezone.localdate()
    s = str(val).strip()[:10]
    try:
        return date.fromisoformat(s)
    except ValueError:
        return fallback or timezone.localdate()


def _format_phone(raw: str) -> str:
    digits = re.sub(r'\D', '', raw or '')
    if len(digits) == 10:
        return f'+91 {digits}'
    if len(digits) == 12 and digits.startswith('91'):
        return f'+91 {digits[2:]}'
    return (raw or '').strip()


def _map_paid_via(mode: str) -> str:
    m = (mode or '').lower()
    if 'bank' in m:
        return 'BANK'
    if 'upi' in m:
        return 'UPI'
    return 'CASH'


class Command(BaseCommand):
    help = 'Import labours, attendance, advances, transfers, expenses, and challans from legacy API.'

    def add_arguments(self, parser):
        parser.add_argument(
            '--url',
            default='https://construction-payroll.onrender.com/api',
            help='Base API URL of the legacy Construction Payroll site',
        )

    def handle(self, *args, **options):
        base = options['url'].rstrip('/')
        self.stdout.write(f'Fetching data from {base} ...')

        labours_data = _fetch_json(f'{base}/labours')
        legacy_map = {}
        created_labours = 0
        updated_labours = 0

        for item in labours_data:
            full_name = ' '.join((item.get('name') or '').split()).title()
            if not full_name:
                continue

            trade = Labour.ROLE_MISTRY if (item.get('type') or '').lower() == 'mistry' else Labour.ROLE_HELPER
            try:
                wage = Decimal(str(item.get('dailyWage') or 0))
            except InvalidOperation:
                wage = Decimal('0.00')

            bank = item.get('bankDetails') or {}
            if not isinstance(bank, dict):
                bank = {}

            pref = Labour.PREF_BANK if 'bank' in (item.get('paymentMode') or '').lower() else Labour.PREF_UPI
            joining = _parse_date(item.get('joining') or item.get('createdAt'))

            defaults = {
                'phone': _format_phone(item.get('mobile')),
                'trade_role': trade,
                'daily_wage': wage,
                'joining_date': joining,
                'aadhaar_number': (item.get('aadhar') or '').strip(),
                'address': (item.get('address') or '').strip(),
                'is_active': (item.get('status') or 'Active').lower() == 'active',
                'payment_preference': pref,
                'upi_id': (item.get('upiId') or '').strip().lower(),
                'account_holder_name': (bank.get('accountHolderName') or '').strip().upper(),
                'bank_name': (bank.get('bankName') or '').strip().upper(),
                'branch_name': (bank.get('branchName') or '').strip().title(),
                'account_number': (bank.get('accountNumber') or '').strip(),
                'ifsc_code': (bank.get('ifscCode') or '').strip().upper(),
            }

            labour, created = Labour.objects.update_or_create(
                full_name=full_name,
                defaults=defaults,
            )

            photo_val = item.get('photo') or ''
            if photo_val.startswith('data:image/') and ';base64,' in photo_val and not labour.photo:
                try:
                    header, b64data = photo_val.split(';base64,', 1)
                    ext = header.split('/')[-1].split('+')[0] or 'jpg'
                    labour.photo.save(
                        f"{item.get('id', labour.id)}.{ext}",
                        ContentFile(base64.b64decode(b64data)),
                        save=True,
                    )
                except Exception:
                    pass

            if created:
                created_labours += 1
            else:
                updated_labours += 1

            if item.get('id'):
                legacy_map[item['id']] = labour

        self.stdout.write(self.style.SUCCESS(f'Labours: {created_labours} created, {updated_labours} updated.'))

        # Attendance
        att_data = _fetch_json(f'{base}/attendance')
        att_count = 0
        if isinstance(att_data, dict):
            for date_str, workers in att_data.items():
                att_date = _parse_date(date_str)
                if not isinstance(workers, dict):
                    continue
                for leg_id, entry in workers.items():
                    labour = legacy_map.get(leg_id)
                    if not labour or not isinstance(entry, dict):
                        continue
                    day_val = float(entry.get('dayValue') if entry.get('dayValue') is not None else 1)
                    st_raw = (entry.get('status') or '').lower()
                    if st_raw == 'absent' or day_val == 0:
                        status = Attendance.STATUS_ABSENT
                    elif day_val == 0.5 or entry.get('halfDay'):
                        status = Attendance.STATUS_HALF
                    elif day_val == 1.5:
                        status = Attendance.STATUS_ONE_HALF
                    else:
                        status = Attendance.STATUS_PRESENT

                    ot_hours = Decimal(str(entry.get('otHours') or 0))
                    Attendance.objects.update_or_create(
                        labour=labour,
                        date=att_date,
                        defaults={
                            'status': status,
                            'overtime_hours': ot_hours,
                            'remarks': (entry.get('note') or '')[:200],
                        },
                    )
                    att_count += 1
        self.stdout.write(self.style.SUCCESS(f'Attendance: {att_count} records synced.'))

        # Advances
        adv_data = _fetch_json(f'{base}/advances')
        adv_count = 0
        for item in adv_data:
            labour = legacy_map.get(item.get('labourId'))
            if not labour:
                continue
            amt = Decimal(str(item.get('amount') or 0))
            adv_date = _parse_date(item.get('date'))
            _, created = Advance.objects.get_or_create(
                labour=labour,
                advance_date=adv_date,
                amount=amt,
                notes=(item.get('note') or '').strip(),
                defaults={
                    'paid_via': _map_paid_via(item.get('paymentMode')),
                    'reference_number': (item.get('utrNumber') or '').strip(),
                },
            )
            if created:
                adv_count += 1
        self.stdout.write(self.style.SUCCESS(f'Advances: {adv_count} new records imported.'))

        # Transfers
        tr_data = _fetch_json(f'{base}/transfers')
        tr_count = 0
        for item in tr_data:
            labour = legacy_map.get(item.get('labourId'))
            if not labour:
                continue
            amt = Decimal(str(item.get('amount') or 0))
            tr_date = _parse_date(item.get('date'))
            _, created = WageTransfer.objects.get_or_create(
                labour=labour,
                transfer_date=tr_date,
                amount=amt,
                for_month=tr_date.month,
                for_year=tr_date.year,
                defaults={
                    'payment_method': WageTransfer.METHOD_BANK if 'bank' in (item.get('paymentMode') or '').lower() else WageTransfer.METHOD_UPI,
                    'reference_number': (item.get('utrNumber') or '').strip(),
                    'notes': (item.get('note') or '').strip(),
                },
            )
            if created:
                tr_count += 1
        self.stdout.write(self.style.SUCCESS(f'Transfers: {tr_count} new records imported.'))

        # Misc Expenses
        exp_data = _fetch_json(f'{base}/misc-expenses')
        exp_count = 0
        for item in exp_data:
            amt = Decimal(str(item.get('amount') or 0))
            exp_date = _parse_date(item.get('date'))
            labour = legacy_map.get(item.get('labourId')) if item.get('labourId') else None
            _, created = Expense.objects.get_or_create(
                expense_date=exp_date,
                amount=amt,
                notes=(item.get('note') or item.get('remarks') or '').strip(),
                defaults={
                    'labour': labour,
                    'title': (item.get('category') or 'Misc Expense')[:160],
                },
            )
            if created:
                exp_count += 1
        self.stdout.write(self.style.SUCCESS(f'Misc Expenses: {exp_count} new records imported.'))

        # Challans
        ch_data = _fetch_json(f'{base}/challans')
        ch_count = 0
        for item in ch_data:
            ch_no = (item.get('challanNo') or item.get('id') or '').strip().upper()
            if not ch_no:
                continue
            _, created = Challan.objects.get_or_create(
                challan_number=ch_no,
                defaults={
                    'challan_date': _parse_date(item.get('date')),
                    'supplier_name': (item.get('supplier') or item.get('party') or 'SUPPLIER').strip().upper(),
                    'vehicle_no': (item.get('vehicleNo') or '').strip().upper(),
                    'material_item': (item.get('material') or 'MATERIAL').strip().upper(),
                    'quantity_unit': (item.get('quantity') or '').strip(),
                    'amount': Decimal(str(item.get('amount') or 0)),
                    'remarks': (item.get('remarks') or '').strip(),
                },
            )
            if created:
                ch_count += 1
        self.stdout.write(self.style.SUCCESS(f'Challans: {ch_count} new records imported.'))
