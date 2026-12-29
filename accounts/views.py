import json
import urllib.parse
import urllib.request
from datetime import timedelta
from decimal import Decimal
from django.contrib import messages
from django.contrib.auth import logout, update_session_auth_hash
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.db.models import Count, Q, Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone

from attendance.models import Attendance
from finance.models import Challan, Expense
from labour.models import Labour
from payroll.models import WageTransfer
from payroll.services import get_monthly_wage_summary
from projects.models import Project, WorkProgress

from .decorators import admin_required, module_required, superadmin_required, supervisor_required
from .forms import (
    AdminCreationForm,
    AdminUpdateForm,
    ForcePasswordChangeForm,
    ForgotPasswordForm,
    SupervisorCreationForm,
    SupervisorUpdateForm,
)
from .models import ActivityLog, MonthLock, PasswordResetRequest, User, generate_temp_password, log_activity


class PortalLoginView(LoginView):
    template_name = 'accounts/login.html'
    redirect_authenticated_user = False

    def dispatch(self, request, *args, **kwargs):
        if request.method == 'GET' and request.user.is_authenticated:
            portal = request.GET.get('portal', '')
            if not portal:
                return redirect('odoo_apps')
            if portal == 'superadmin' and request.user.is_superadmin_role:
                return redirect('odoo_apps')
            if portal == 'admin' and request.user.is_admin_role and not request.user.is_superadmin_role:
                return redirect('odoo_apps')
            if portal == 'supervisor' and request.user.is_supervisor_role:
                return redirect('odoo_apps')
            # Logged-in user clicked a different portal's login link: clear old session so login form works cleanly
            logout(request)
        return super().dispatch(request, *args, **kwargs)

    def get_success_url(self):
        if getattr(self.request.user, 'must_change_password', False):
            return reverse('force_password_change')
        return reverse('odoo_apps')

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        portal = self.request.GET.get('portal', '') or self.request.POST.get('portal', '')
        if portal not in ('superadmin', 'admin', 'supervisor'):
            next_url = self.request.GET.get('next', '')
            if 'superadmin' in next_url:
                portal = 'superadmin'
            elif 'supervisor' in next_url:
                portal = 'supervisor'
            elif 'admin' in next_url:
                portal = 'admin'
        ctx['portal'] = portal
        return ctx

    def form_valid(self, form):
        portal = self.request.POST.get('portal', '') or self.request.GET.get('portal', '')
        user = form.get_user()
        if portal == 'superadmin' and not user.is_superadmin_role:
            messages.error(self.request, 'Access denied: Only Superadmin can sign in to the Superadmin Portal.')
            return self.form_invalid(form)
        if portal == 'admin':
            if user.is_supervisor_role:
                messages.error(self.request, 'Access denied: Supervisors must sign in via the Supervisor Portal.')
                return self.form_invalid(form)
            if user.is_superadmin_role:
                messages.error(self.request, 'Superadmin account cannot sign in here — please use the Superadmin Portal, or sign in with an Admin account.')
                return self.form_invalid(form)
        if portal == 'supervisor' and not user.is_supervisor_role:
            messages.error(self.request, 'Access denied: Please use the Superadmin or Admin Portal for this account.')
            return self.form_invalid(form)
        return super().form_valid(form)


def csrf_failure_view(request, reason=''):
    messages.warning(request, 'Your session expired or the page was stale. Please try again.')
    return redirect(request.META.get('HTTP_REFERER') or 'login')


def home_portal(request):
    if request.user.is_authenticated:
        return redirect('portal_redirect')
    return render(request, 'accounts/home.html')


@login_required
def portal_redirect(request):
    return redirect('odoo_apps')


@login_required
def force_password_change(request):
    if request.method == 'POST':
        form = ForcePasswordChangeForm(request.user, request.POST)
        if form.is_valid():
            user = form.save()
            user.must_change_password = False
            user.save(update_fields=['must_change_password'])
            update_session_auth_hash(request, user)
            messages.success(request, 'Your new password has been set successfully.')
            return redirect('odoo_apps')
    else:
        form = ForcePasswordChangeForm(request.user)
    return render(request, 'accounts/force_password_change.html', {'form': form})


def forgot_password_request(request):
    if request.method == 'POST':
        form = ForgotPasswordForm(request.POST)
        if form.is_valid():
            username = form.cleaned_data['username'].strip()
            note = form.cleaned_data.get('note', '').strip()
            target_user = User.objects.filter(username__iexact=username).first()
            if not target_user:
                messages.error(request, f'No account found with username "{username}".')
            elif target_user.is_superadmin_role:
                messages.error(request, 'Superadmin password cannot be reset via this form.')
            else:
                existing = PasswordResetRequest.objects.filter(
                    user=target_user, status=PasswordResetRequest.STATUS_PENDING
                ).first()
                if existing:
                    if note:
                        existing.note = note
                        existing.save(update_fields=['note'])
                    messages.info(request, f'A password reset request for "{target_user.username}" is already pending approval.')
                else:
                    PasswordResetRequest.objects.create(user=target_user, note=note)
                    approver = 'Superadmin' if target_user.is_admin_role else 'Admin'
                    messages.success(
                        request,
                        f'Password reset request submitted for "{target_user.username}". Your {approver} will approve it and share your new temporary password.',
                    )
                return redirect('login')
    else:
        form = ForgotPasswordForm()
    return render(request, 'accounts/forgot_password.html', {'form': form})


@login_required
def odoo_apps(request):
    return render(request, 'accounts/odoo_apps.html')


@login_required
def my_profile(request):
    user = User.objects.select_related('assigned_project').get(pk=request.user.pk)
    assigned_labour_count = Labour.objects.filter(assigned_supervisor=user, is_active=True).count() if user.is_supervisor_role else 0
    return render(request, 'accounts/my_profile.html', {
        'profile_user': user,
        'assigned_labour_count': assigned_labour_count,
    })


@admin_required
def admin_dashboard(request):
    today = timezone.localdate()
    total_labour = Labour.objects.filter(is_active=True).count()
    total_supervisors = User.objects.filter(role=User.ROLE_SUPERVISOR, is_active=True).count()

    today_attendance = Attendance.objects.filter(date=today)
    present_today = today_attendance.filter(status__in=[Attendance.STATUS_PRESENT, Attendance.STATUS_HALF]).count()

    summary_rows, totals = get_monthly_wage_summary(today.month, today.year)
    monthly_expenses = (
        Expense.objects.filter(expense_date__month=today.month, expense_date__year=today.year)
        .aggregate(total=Sum('amount'))['total']
        or Decimal('0.00')
    )
    pending_challans = Challan.objects.filter(status=Challan.STATUS_PENDING).count()
    active_projects = Project.objects.filter(status=Project.STATUS_ACTIVE).count()
    monthly_challans = (
        Challan.objects.filter(challan_date__month=today.month, challan_date__year=today.year)
        .aggregate(total=Sum('amount'))['total']
        or Decimal('0.00')
    )
    from finance.models import Advance
    from projects.models import ClientPayment

    recent_transfers = WageTransfer.objects.select_related('labour')[:5]
    recent_expenses = Expense.objects.select_related('project')[:5]
    recent_advances = Advance.objects.select_related('labour')[:5]
    recent_progress = WorkProgress.objects.select_related('project')[:5]

    active_proj_list = list(Project.objects.filter(status=Project.STATUS_ACTIVE)[:5])
    active_proj_ids = [p.id for p in active_proj_list]

    rec_map = dict(
        ClientPayment.objects.filter(project_id__in=active_proj_ids)
        .values_list('project_id')
        .annotate(total=Sum('amount'))
    )
    chal_map = dict(
        Challan.objects.filter(project_id__in=active_proj_ids)
        .values_list('project_id')
        .annotate(total=Sum('amount'))
    )
    exp_map = dict(
        Expense.objects.filter(project_id__in=active_proj_ids)
        .values_list('project_id')
        .annotate(total=Sum('amount'))
    )
    lab_map = {}
    for att in Attendance.objects.filter(project_id__in=active_proj_ids).select_related('labour'):
        lab_map[att.project_id] = lab_map.get(att.project_id, Decimal('0.00')) + att.wage_earned

    project_snapshots = []
    for p in active_proj_list:
        rec = rec_map.get(p.id) or Decimal('0.00')
        l_cost = lab_map.get(p.id) or Decimal('0.00')
        c_cost = chal_map.get(p.id) or Decimal('0.00')
        e_cost = exp_map.get(p.id) or Decimal('0.00')
        t_cost = l_cost + c_cost + e_cost
        project_snapshots.append({
            'project': p,
            'received': rec,
            'cost': t_cost,
            'profit': rec - t_cost,
        })

    week_start = today - timedelta(days=6)
    day_counts = {}
    for row in (
        Attendance.objects.filter(date__range=(week_start, today))
        .values('date', 'status')
        .annotate(c=Count('id'))
    ):
        day_counts[(row['date'], row['status'])] = row['c']

    chart_labels = []
    chart_present = []
    chart_absent = []
    for offset in range(6, -1, -1):
        d = today - timedelta(days=offset)
        chart_labels.append(d.strftime('%d %b'))
        present_c = (
            day_counts.get((d, Attendance.STATUS_PRESENT), 0)
            + day_counts.get((d, Attendance.STATUS_HALF), 0)
            + day_counts.get((d, Attendance.STATUS_ONE_HALF), 0)
        )
        chart_present.append(present_c)
        chart_absent.append(day_counts.get((d, Attendance.STATUS_ABSENT), 0))

    attendance_pct = int((present_today / total_labour) * 100) if total_labour else 0

    return render(request, 'accounts/admin_dashboard.html', {
        'today': today,
        'total_labour': total_labour,
        'total_supervisors': total_supervisors,
        'present_today': present_today,
        'attendance_pct': attendance_pct,
        'totals': totals,
        'monthly_expenses': monthly_expenses,
        'monthly_challans': monthly_challans,
        'pending_challans': pending_challans,
        'active_projects': active_projects,
        'recent_transfers': recent_transfers,
        'recent_expenses': recent_expenses,
        'recent_advances': recent_advances,
        'recent_progress': recent_progress,
        'project_snapshots': project_snapshots,
        'chart_labels_json': json.dumps(chart_labels),
        'chart_present_json': json.dumps(chart_present),
        'chart_absent_json': json.dumps(chart_absent),
    })


@supervisor_required
def supervisor_dashboard(request):
    today = timezone.localdate()
    has_assigned = request.user.assigned_labours.exists()
    labours = Labour.objects.filter(is_active=True)
    if has_assigned:
        labours = labours.filter(assigned_supervisor=request.user)

    total_labour = labours.count()
    status_counts = {
        row['status']: row['c']
        for row in (
            Attendance.objects.filter(date=today, labour__in=labours)
            .values('status')
            .annotate(c=Count('id'))
        )
    }
    present_count = status_counts.get(Attendance.STATUS_PRESENT, 0)
    half_count = status_counts.get(Attendance.STATUS_HALF, 0)
    absent_count = status_counts.get(Attendance.STATUS_ABSENT, 0)
    marked_total = sum(status_counts.values())
    unmarked_count = max(0, total_labour - marked_total)

    _, totals = get_monthly_wage_summary(
        today.month,
        today.year,
        supervisor=request.user if has_assigned else None,
    )

    attendance_pct = int(((present_count + half_count) / total_labour) * 100) if total_labour else 0

    week_start = today - timedelta(days=6)
    day_counts = {}
    for row in (
        Attendance.objects.filter(date__range=(week_start, today), labour__in=labours)
        .values('date', 'status')
        .annotate(c=Count('id'))
    ):
        day_counts[(row['date'], row['status'])] = row['c']

    chart_labels = []
    chart_present = []
    chart_absent = []
    for offset in range(6, -1, -1):
        d = today - timedelta(days=offset)
        chart_labels.append(d.strftime('%d %b'))
        present_c = (
            day_counts.get((d, Attendance.STATUS_PRESENT), 0)
            + day_counts.get((d, Attendance.STATUS_HALF), 0)
            + day_counts.get((d, Attendance.STATUS_ONE_HALF), 0)
        )
        chart_present.append(present_c)
        chart_absent.append(day_counts.get((d, Attendance.STATUS_ABSENT), 0))

    recent_attendance = (
        Attendance.objects.filter(date=today, labour__in=labours)
        .select_related('labour', 'project')
        .order_by('-updated_at')[:8]
    )
    recent_progress = WorkProgress.objects.select_related('project')[:5]
    ongoing_tasks = WorkProgress.objects.filter(status=WorkProgress.STATUS_ONGOING).count()
    completed_tasks = WorkProgress.objects.filter(status=WorkProgress.STATUS_COMPLETED).count()

    return render(request, 'accounts/supervisor_dashboard.html', {
        'today': today,
        'total_labour': total_labour,
        'present_count': present_count,
        'half_count': half_count,
        'absent_count': absent_count,
        'unmarked_count': unmarked_count,
        'attendance_pct': attendance_pct,
        'totals': totals,
        'recent_attendance': recent_attendance,
        'recent_progress': recent_progress,
        'ongoing_tasks': ongoing_tasks,
        'completed_tasks': completed_tasks,
        'chart_labels_json': json.dumps(chart_labels),
        'chart_present_json': json.dumps(chart_present),
        'chart_absent_json': json.dumps(chart_absent),
    })


@module_required('can_manage_supervisors')
def supervisor_list(request):
    if request.method == 'POST':
        form = SupervisorCreationForm(request.POST, request.FILES)
        if form.is_valid():
            supervisor = form.save()
            request.session['last_generated_credential'] = {
                'role': 'Supervisor',
                'username': supervisor.username,
                'password': supervisor.generated_temp_password,
            }
            messages.success(
                request,
                f'Supervisor "{supervisor.username}" created with temporary password: {supervisor.generated_temp_password}',
            )
            return redirect('supervisor_list')
    else:
        form = SupervisorCreationForm()

    q = request.GET.get('q', '').strip()
    status = request.GET.get('status', 'all')
    supervisors = (
        User.objects.filter(role=User.ROLE_SUPERVISOR)
        .select_related('assigned_project')
        .annotate(labour_count=Count('assigned_labours'))
        .order_by('-date_joined')
    )

    if status == 'active':
        supervisors = supervisors.filter(is_active=True)
    elif status == 'inactive':
        supervisors = supervisors.filter(is_active=False)

    if q:
        supervisors = supervisors.filter(
            Q(username__icontains=q)
            | Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
            | Q(phone__icontains=q)
            | Q(employee_code__icontains=q)
            | Q(site_name__icontains=q)
        )

    all_sups = User.objects.filter(role=User.ROLE_SUPERVISOR)
    pending_resets = PasswordResetRequest.objects.filter(
        user__role=User.ROLE_SUPERVISOR, status=PasswordResetRequest.STATUS_PENDING
    ).select_related('user')
    recent_resets = PasswordResetRequest.objects.filter(
        user__role=User.ROLE_SUPERVISOR, status=PasswordResetRequest.STATUS_APPROVED
    ).select_related('user', 'handled_by')[:5]
    last_cred = request.session.pop('last_generated_credential', None)
    return render(request, 'accounts/supervisor_list.html', {
        'supervisors': supervisors,
        'form': form,
        'q': q,
        'status': status,
        'total_sups': all_sups.count(),
        'active_sups': all_sups.filter(is_active=True).count(),
        'pending_resets': pending_resets,
        'recent_resets': recent_resets,
        'last_cred': last_cred,
    })


@module_required('can_manage_supervisors')
def supervisor_toggle_active(request, pk):
    supervisor = get_object_or_404(User, pk=pk, role=User.ROLE_SUPERVISOR)
    if request.method == 'POST':
        supervisor.is_active = not supervisor.is_active
        supervisor.save(update_fields=['is_active'])
        state = 'activated' if supervisor.is_active else 'deactivated'
        messages.success(request, f'Supervisor "{supervisor.username}" {state}.')
    return redirect('supervisor_list')


@module_required('can_manage_supervisors')
def supervisor_edit(request, pk):
    supervisor = get_object_or_404(User, pk=pk, role=User.ROLE_SUPERVISOR)
    if request.method == 'POST':
        form = SupervisorUpdateForm(request.POST, request.FILES, instance=supervisor)
        if form.is_valid():
            form.save()
            messages.success(request, f'Supervisor "{supervisor.username}" updated.')
            return redirect('supervisor_list')
    else:
        form = SupervisorUpdateForm(instance=supervisor)
    return render(request, 'accounts/supervisor_edit.html', {
        'form': form,
        'supervisor': supervisor,
    })


@module_required('can_manage_supervisors')
def supervisor_delete(request, pk):
    supervisor = get_object_or_404(User, pk=pk, role=User.ROLE_SUPERVISOR)
    if request.method == 'POST':
        username = supervisor.username
        supervisor.delete()
        messages.success(request, f'Supervisor "{username}" deleted.')
    return redirect('supervisor_list')


@superadmin_required
def admin_list(request):
    import csv
    if request.method == 'POST':
        form = AdminCreationForm(request.POST, request.FILES)
        if form.is_valid():
            adm = form.save()
            request.session['last_generated_credential'] = {
                'role': 'Admin',
                'username': adm.username,
                'password': adm.generated_temp_password,
            }
            messages.success(
                request,
                f'Admin "{adm.username}" created with temporary password: {adm.generated_temp_password}',
            )
            return redirect('admin_list')
    else:
        form = AdminCreationForm()

    q = request.GET.get('q', '').strip()
    status = request.GET.get('status', 'all')
    project_id = request.GET.get('project', '')

    admins = (
        User.objects.filter(role=User.ROLE_ADMIN, is_superuser=False)
        .select_related('assigned_project')
        .order_by('-date_joined')
    )
    if status == 'active':
        admins = admins.filter(is_active=True)
    elif status == 'inactive':
        admins = admins.filter(is_active=False)
    if project_id:
        admins = admins.filter(assigned_project_id=project_id)
    if q:
        admins = admins.filter(
            Q(username__icontains=q)
            | Q(first_name__icontains=q)
            | Q(last_name__icontains=q)
            | Q(phone__icontains=q)
            | Q(employee_code__icontains=q)
            | Q(site_name__icontains=q)
        )

    if request.GET.get('export') == 'csv':
        resp = HttpResponse(content_type='text/csv')
        resp['Content-Disposition'] = 'attachment; filename="specific_admins.csv"'
        writer = csv.writer(resp)
        writer.writerow(['Username', 'Full Name', 'Admin Code', 'Designation', 'Assigned Project', 'Phone', 'Status', 'Labour', 'Payroll', 'Finance', 'Projects', 'Supervisors'])
        for a in admins:
            writer.writerow([
                a.username, a.get_full_name(), a.employee_code, a.site_name,
                a.assigned_project.name if a.assigned_project else 'All Projects',
                a.phone, 'Active' if a.is_active else 'Inactive',
                a.can_manage_labour, a.can_manage_payroll, a.can_manage_finance,
                a.can_manage_projects, a.can_manage_supervisors,
            ])
        return resp

    all_admins = User.objects.filter(role=User.ROLE_ADMIN, is_superuser=False)
    pending_resets = PasswordResetRequest.objects.filter(
        user__role=User.ROLE_ADMIN, user__is_superuser=False, status=PasswordResetRequest.STATUS_PENDING
    ).select_related('user')
    recent_resets = PasswordResetRequest.objects.filter(
        user__role=User.ROLE_ADMIN, user__is_superuser=False, status=PasswordResetRequest.STATUS_APPROVED
    ).select_related('user', 'handled_by')[:5]
    last_cred = request.session.pop('last_generated_credential', None)
    return render(request, 'accounts/admin_list.html', {
        'admins': admins,
        'form': form,
        'q': q,
        'status': status,
        'project_id': project_id,
        'projects': Project.objects.all(),
        'total_admins': all_admins.count(),
        'active_admins': all_admins.filter(is_active=True).count(),
        'inactive_admins': all_admins.filter(is_active=False).count(),
        'total_supervisors': User.objects.filter(role=User.ROLE_SUPERVISOR).count(),
        'pending_resets': pending_resets,
        'recent_resets': recent_resets,
        'last_cred': last_cred,
    })


@superadmin_required
def admin_toggle_active(request, pk):
    adm = get_object_or_404(User, pk=pk, role=User.ROLE_ADMIN, is_superuser=False)
    if request.method == 'POST':
        adm.is_active = not adm.is_active
        adm.save(update_fields=['is_active'])
        state = 'activated' if adm.is_active else 'deactivated'
        messages.success(request, f'Admin "{adm.username}" {state}.')
    return redirect('admin_list')


@superadmin_required
def admin_edit(request, pk):
    adm = get_object_or_404(User, pk=pk, role=User.ROLE_ADMIN, is_superuser=False)
    if request.method == 'POST':
        form = AdminUpdateForm(request.POST, request.FILES, instance=adm)
        if form.is_valid():
            form.save()
            messages.success(request, f'Admin "{adm.username}" updated.')
            return redirect('admin_list')
    else:
        form = AdminUpdateForm(instance=adm)
    return render(request, 'accounts/admin_edit.html', {
        'form': form,
        'admin_user': adm,
    })


@superadmin_required
def admin_delete(request, pk):
    adm = get_object_or_404(User, pk=pk, role=User.ROLE_ADMIN, is_superuser=False)
    if request.method == 'POST':
        if adm.pk == request.user.pk:
            messages.error(request, 'You cannot delete your own account.')
        else:
            username = adm.username
            adm.delete()
            messages.success(request, f'Admin "{username}" deleted.')
    return redirect('admin_list')


@admin_required
def approve_password_reset(request, pk):
    req = get_object_or_404(PasswordResetRequest, pk=pk, status=PasswordResetRequest.STATUS_PENDING)
    if req.user.is_admin_role and not request.user.is_superadmin_role:
        messages.error(request, 'Only Superadmin can reset an Admin password.')
        return redirect('supervisor_list')
    if request.method == 'POST':
        new_pwd = generate_temp_password()
        req.user.set_password(new_pwd)
        req.user.must_change_password = True
        req.user.save(update_fields=['password', 'must_change_password'])
        req.status = PasswordResetRequest.STATUS_APPROVED
        req.generated_password = new_pwd
        req.handled_by = request.user
        req.handled_at = timezone.now()
        req.save()
        request.session['last_generated_credential'] = {
            'role': req.user.get_role_display(),
            'username': req.user.username,
            'password': new_pwd,
        }
        messages.success(request, f'New temporary password generated for "{req.user.username}": {new_pwd}')
    return redirect('admin_list' if req.user.is_admin_role else 'supervisor_list')


@admin_required
def reject_password_reset(request, pk):
    req = get_object_or_404(PasswordResetRequest, pk=pk, status=PasswordResetRequest.STATUS_PENDING)
    if req.user.is_admin_role and not request.user.is_superadmin_role:
        messages.error(request, 'Only Superadmin can reject an Admin password reset.')
        return redirect('supervisor_list')
    if request.method == 'POST':
        req.status = PasswordResetRequest.STATUS_REJECTED
        req.handled_by = request.user
        req.handled_at = timezone.now()
        req.save()
        messages.info(request, f'Password reset request for "{req.user.username}" rejected.')
    return redirect('admin_list' if req.user.is_admin_role else 'supervisor_list')


@admin_required
def month_lock_list(request):
    import calendar
    today = timezone.localdate()
    locks = MonthLock.objects.select_related('locked_by').all()
    months = [(i, calendar.month_name[i]) for i in range(1, 13)]
    years = [today.year - 1, today.year, today.year + 1]
    return render(request, 'accounts/month_lock_list.html', {
        'locks': locks,
        'months': months,
        'years': years,
        'current_month': today.month,
        'current_year': today.year,
    })


@admin_required
def toggle_month_lock(request):
    if request.method == 'POST':
        try:
            month = int(request.POST.get('month', 0))
            year = int(request.POST.get('year', 0))
        except (TypeError, ValueError):
            month, year = 0, 0
        note = request.POST.get('note', '').strip()[:200]
        if 1 <= month <= 12 and 2020 <= year <= 2050:
            lock_obj, created = MonthLock.objects.get_or_create(
                month=month, year=year,
                defaults={'is_locked': True, 'locked_by': request.user, 'note': note},
            )
            if not created:
                lock_obj.is_locked = not lock_obj.is_locked
                lock_obj.locked_by = request.user
                if note:
                    lock_obj.note = note
                lock_obj.save()
            state = 'locked' if lock_obj.is_locked else 'unlocked'
            log_activity(request.user, 'LOCK' if lock_obj.is_locked else 'UNLOCK', 'MonthLock', f'{month:02d}/{year}', note)
            messages.success(request, f'Month {month:02d}/{year} {state}.')
    return redirect('month_lock_list')


@admin_required
def audit_log_list(request):
    q = request.GET.get('q', '').strip()
    module = request.GET.get('module', '').strip()
    logs = ActivityLog.objects.select_related('user').all()
    if module:
        logs = logs.filter(module__iexact=module)
    if q:
        logs = logs.filter(
            Q(object_repr__icontains=q) | Q(details__icontains=q) | Q(user__username__icontains=q)
        )
    modules = ActivityLog.objects.values_list('module', flat=True).distinct()
    return render(request, 'accounts/audit_log_list.html', {
        'logs': logs[:200],
        'q': q,
        'module': module,
        'modules': modules,
    })


@login_required
def form_suggestions_api(request):
    """Return distinct previously entered values for form fields as dropdown suggestions."""
    def _distinct(qs, field, limit=40):
        vals = qs.exclude(**{field: ''}).values_list(field, flat=True).distinct()[:limit]
        return sorted({v.strip() for v in vals if v and v.strip()})

    data = {
        'supplier_name': _distinct(Challan.objects, 'supplier_name'),
        'supplier_phone': _distinct(Challan.objects, 'supplier_phone'),
        'driver_name': _distinct(Challan.objects, 'driver_name'),
        'driver_phone': _distinct(Challan.objects, 'driver_phone'),
        'vehicle_no': _distinct(Challan.objects, 'vehicle_no'),
        'unloaded_by': _distinct(Challan.objects, 'unloaded_by'),
        'account_of': _distinct(Challan.objects, 'account_of'),
        'material_item': _distinct(Challan.objects, 'material_item'),
        'wing': sorted(set(_distinct(Challan.objects, 'wing') + _distinct(WorkProgress.objects, 'wing'))),
        'order_ref': _distinct(Challan.objects, 'order_ref'),
        'task_category': _distinct(WorkProgress.objects, 'task_category'),
        'task_name': _distinct(WorkProgress.objects, 'task_name'),
        'step_name': _distinct(WorkProgress.objects, 'step_name'),
        'location': sorted(set(_distinct(WorkProgress.objects, 'location') + _distinct(Project.objects, 'location'))),
        'flat_or_unit': _distinct(WorkProgress.objects, 'flat_or_unit'),
        'bank_name': _distinct(Labour.objects, 'bank_name'),
        'branch_name': _distinct(Labour.objects, 'branch_name'),
        'client_name': _distinct(Project.objects, 'client_name'),
    }
    return JsonResponse(data)


@login_required
def global_search(request):
    q = request.GET.get('q', '').strip()
    labours = []
    projects = []
    challans = []
    tasks = []
    if q:
        if request.user.is_admin_role:
            labours = Labour.objects.filter(
                Q(full_name__icontains=q) | Q(phone__icontains=q) | Q(trade_role__icontains=q)
            )[:15]
            projects = Project.objects.filter(
                Q(name__icontains=q) | Q(client_name__icontains=q) | Q(location__icontains=q)
            )[:15]
            challans = Challan.objects.filter(
                Q(challan_number__icontains=q) | Q(supplier_name__icontains=q) | Q(material_item__icontains=q)
            )[:15]
        tasks = WorkProgress.objects.select_related('project').filter(
            Q(task_name__icontains=q) | Q(step_name__icontains=q) | Q(flat_or_unit__icontains=q) | Q(wing__icontains=q)
        )[:15]

    return render(request, 'accounts/global_search.html', {
        'q': q,
        'labours': labours,
        'projects': projects,
        'challans': challans,
        'tasks': tasks,
    })


@login_required
def india_location_lookup(request):
    pin = request.GET.get('pin', '').strip()
    q = request.GET.get('q', '').strip()

    if pin and pin.isdigit() and len(pin) == 6:
        try:
            with urllib.request.urlopen(f'https://api.postalpincode.in/pincode/{pin}', timeout=8) as r:
                data = json.loads(r.read().decode('utf-8'))
            if isinstance(data, list) and data[0].get('Status') == 'Success':
                pos = data[0].get('PostOffice') or []
                talukas = sorted({po['Block'] for po in pos if po.get('Block') and po['Block'] != 'NA'})
                cities = sorted({po['Name'] for po in pos if po.get('Name')})
                first = pos[0] if pos else {}
                return JsonResponse({
                    'ok': True,
                    'state': first.get('State', ''),
                    'district': first.get('District', ''),
                    'talukas': talukas,
                    'cities': cities,
                })
        except Exception:
            pass
        return JsonResponse({'ok': False})

    if q and len(q) >= 3:
        try:
            encoded = urllib.parse.quote(q)
            with urllib.request.urlopen(f'https://api.postalpincode.in/postoffice/{encoded}', timeout=8) as r:
                data = json.loads(r.read().decode('utf-8'))
            if isinstance(data, list) and data[0].get('Status') == 'Success':
                pos = data[0].get('PostOffice') or []
                matches = [
                    {
                        'name': po.get('Name', ''),
                        'taluka': po.get('Block', '') if po.get('Block') != 'NA' else '',
                        'district': po.get('District', ''),
                        'state': po.get('State', ''),
                        'pincode': po.get('Pincode', ''),
                    }
                    for po in pos[:25]
                ]
                return JsonResponse({'ok': True, 'matches': matches})
        except Exception:
            pass
        return JsonResponse({'ok': False, 'matches': []})

    return JsonResponse({'ok': False})
