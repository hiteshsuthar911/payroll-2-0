from decimal import Decimal
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from accounts.models import User
from attendance.models import Attendance
from finance.models import Challan, Expense
from labour.models import Labour
from payroll.models import WageTransfer
from projects.models import ClientPayment, Project, WorkProgress


class PayrollPortalTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user(
            username='admin_test',
            password='password123',
            role=User.ROLE_ADMIN,
        )
        self.supervisor = User.objects.create_user(
            username='sup_test',
            password='password123',
            role=User.ROLE_SUPERVISOR,
            site_name='Site A',
        )
        self.labour = Labour.objects.create(
            full_name='Ramesh Kumar',
            phone='9876543210',
            trade_role='Mason',
            daily_wage=Decimal('800.00'),
            payment_preference=Labour.PREF_UPI,
            upi_id='ramesh@upi',
            assigned_supervisor=self.supervisor,
        )

    def test_admin_portal_pages_load(self):
        self.client.login(username='admin_test', password='password123')
        for url_name in (
            'admin_dashboard',
            'labour_list',
            'labour_create',
            'labour_cards',
            'admin_attendance_cards',
            'bank_upi_transfers',
            'transfer_history',
            'monthly_summary',
            'expense_list',
            'challan_list',
            'supervisor_list',
            'project_list',
            'project_pnl',
            'client_payment_list',
            'work_progress_list',
            'project_plan_list',
        ):
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200, f'Failed on {url_name}')

    def test_supervisor_portal_and_role_isolation(self):
        self.client.login(username='sup_test', password='password123')
        for url_name in (
            'supervisor_dashboard',
            'daily_attendance',
            'attendance_sheet',
            'wage_report',
            'monthly_summary',
        ):
            resp = self.client.get(reverse(url_name))
            self.assertEqual(resp.status_code, 200, f'Failed on {url_name}')

        # Supervisor must be redirected away from Admin routes
        resp = self.client.get(reverse('labour_list'))
        self.assertRedirects(resp, reverse('supervisor_dashboard'))

    def test_login_always_opens_apps_page(self):
        resp = self.client.post(reverse('login'), {'username': 'admin_test', 'password': 'password123'})
        self.assertRedirects(resp, reverse('odoo_apps'))
        self.client.logout()
        resp = self.client.post(reverse('login'), {'username': 'sup_test', 'password': 'password123'})
        self.assertRedirects(resp, reverse('odoo_apps'))

    def test_superadmin_portal_creates_specific_admin(self):
        superadmin = User.objects.create_superuser(username='super_test', password='password123', email='sa@example.com')
        # Regular admin cannot access superadmin portal
        self.client.force_login(self.admin)
        resp = self.client.get(reverse('admin_list'))
        self.assertRedirects(resp, reverse('odoo_apps'))

        # Superadmin can access and create a specific admin with auto-generated password
        self.client.force_login(superadmin)
        resp = self.client.get(reverse('admin_list'))
        self.assertEqual(resp.status_code, 200)
        resp = self.client.post(reverse('admin_list'), {
            'username': 'accounts_admin',
            'first_name': 'Neha',
            'last_name': 'Patel',
            'employee_code': 'ADM-001',
            'site_name': 'Accounts Admin',
            'phone': '+91 9876543211',
            'can_manage_payroll': 'on',
            'can_manage_finance': 'on',
        })
        self.assertEqual(resp.status_code, 302)
        created = User.objects.get(username='accounts_admin')
        self.assertEqual(created.role, User.ROLE_ADMIN)
        self.assertFalse(created.is_superuser)
        self.assertTrue(created.must_change_password)
        self.assertTrue(created.can_manage_payroll)
        self.assertFalse(created.can_manage_labour)

        # New admin must change password on first login
        temp_pwd = self.client.session['last_generated_credential']['password']
        self.client.logout()
        resp = self.client.post(reverse('login'), {'username': 'accounts_admin', 'password': temp_pwd})
        self.assertRedirects(resp, reverse('force_password_change'))
        resp = self.client.post(reverse('force_password_change'), {
            'new_password1': 'MyNewPass@999',
            'new_password2': 'MyNewPass@999',
        })
        self.assertRedirects(resp, reverse('odoo_apps'))
        created.refresh_from_db()
        self.assertFalse(created.must_change_password)

        # Forgot password -> Superadmin approves -> new random password generated
        self.client.logout()
        resp = self.client.post(reverse('forgot_password'), {'username': 'accounts_admin', 'note': 'Forgot'})
        self.assertRedirects(resp, reverse('login'))
        from accounts.models import PasswordResetRequest
        req = PasswordResetRequest.objects.get(user=created, status=PasswordResetRequest.STATUS_PENDING)
        self.client.force_login(superadmin)
        resp = self.client.post(reverse('approve_password_reset', args=[req.pk]))
        self.assertRedirects(resp, reverse('admin_list'))
        req.refresh_from_db()
        self.assertEqual(req.status, PasswordResetRequest.STATUS_APPROVED)
        self.assertTrue(bool(req.generated_password))
        created.refresh_from_db()
        self.assertTrue(created.must_change_password)
        self.client.logout()
        resp = self.client.post(reverse('login'), {'username': 'accounts_admin', 'password': req.generated_password})
        self.assertRedirects(resp, reverse('force_password_change'))

    def test_attendance_and_wage_calculation(self):
        self.client.login(username='sup_test', password='password123')
        today = timezone.localdate()
        resp = self.client.post(
            reverse('mark_attendance', args=[self.labour.id]),
            {'date': today.isoformat(), 'status': Attendance.STATUS_PRESENT, 'overtime_hours': '2.0'},
        )
        self.assertEqual(resp.status_code, 302)
        att = Attendance.objects.get(labour=self.labour, date=today)
        # 12h wage = 800 -> hourly = 800/12; 8h + 2h OT = 10h -> 666.67
        self.assertEqual(att.wage_earned, Decimal('666.67'))

        # Test barcode scan attendance
        scan_resp = self.client.post(
            reverse('scan_attendance'),
            {'barcode': f'PAT-{self.labour.id:04d}', 'date': today.isoformat(), 'status': Attendance.STATUS_HALF},
        )
        self.assertEqual(scan_resp.status_code, 302)
        att.refresh_from_db()
        self.assertEqual(att.status, Attendance.STATUS_HALF)

        card_resp = self.client.get(reverse('workman_attendance_card', args=[self.labour.id]))
        self.assertEqual(card_resp.status_code, 200)

    def test_transfer_expense_and_challan_creation(self):
        self.client.login(username='admin_test', password='password123')
        today = timezone.localdate()
        WageTransfer.objects.create(
            labour=self.labour,
            amount=Decimal('500.00'),
            payment_method=WageTransfer.METHOD_UPI,
            reference_number='UPI123456',
            for_month=today.month,
            for_year=today.year,
            transferred_by=self.admin,
        )
        Expense.objects.create(
            title='Cement Bags',
            category='MATERIAL',
            amount=Decimal('2500.00'),
            added_by=self.admin,
        )
        Challan.objects.create(
            challan_number='CH-001',
            challan_date=today,
            supplier_name='SHREE CEMENT SUPPLIERS',
            vehicle_no='MH02AB1234',
            material_item='CEMENT',
            quantity_unit='50 Bags',
            amount=Decimal('18500.00'),
            created_by=self.admin,
        )
        self.assertEqual(WageTransfer.objects.count(), 1)
        self.assertEqual(Expense.objects.count(), 1)
        self.assertEqual(Challan.objects.count(), 1)

    def test_project_pnl_and_work_progress(self):
        bldg = Project.objects.create(
            name='Sunshine Residency',
            project_type=Project.TYPE_RESIDENTIAL,
            contract_amount=Decimal('500000.00'),
        )
        flat = Project.objects.create(
            name='Flat 402 Civil',
            project_type=Project.TYPE_CIVIL,
            contract_amount=Decimal('100000.00'),
        )
        today = timezone.localdate()
        # Same worker shifted between two projects
        Attendance.objects.create(
            labour=self.labour,
            project=bldg,
            date=today,
            status=Attendance.STATUS_PRESENT,
            marked_by=self.supervisor,
        )
        ClientPayment.objects.create(project=bldg, amount=Decimal('50000.00'), received_by=self.admin)
        WorkProgress.objects.create(
            project=flat,
            task_name='Brickwork',
            step_name='Fixing Door Frames',
            wing='Wing A',
            floor='4',
            flat_or_unit='Flat 402',
            work_date=today,
            skilled_workers=2,
            unskilled_workers=2,
            cement_bags=5,
            completion_percent=40,
            logged_by=self.supervisor,
        )
        self.client.login(username='admin_test', password='password123')
        resp = self.client.get(reverse('project_pnl'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(WorkProgress.objects.count(), 1)

        # Test 360° Worker Profile, Global Search, and CSV Exports
        self.assertEqual(self.client.get(reverse('labour_profile', args=[self.labour.id])).status_code, 200)
        self.assertEqual(self.client.get(reverse('odoo_apps')).status_code, 200)
        self.assertEqual(self.client.get(reverse('global_search') + '?q=Ramesh').status_code, 200)
        self.assertEqual(self.client.get(reverse('labour_list') + '?export=csv').status_code, 200)
        self.assertEqual(self.client.get(reverse('monthly_summary') + '?export=csv').status_code, 200)
        self.assertEqual(self.client.get(reverse('project_pnl') + '?export=csv').status_code, 200)
