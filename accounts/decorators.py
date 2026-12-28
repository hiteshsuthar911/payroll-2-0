from functools import wraps
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect


def superadmin_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_superadmin_role:
            messages.warning(request, 'Access restricted to Superadmin portal.')
            return redirect('odoo_apps')
        return view_func(request, *args, **kwargs)
    return _wrapped


def admin_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_admin_role:
            messages.warning(request, 'Access restricted to Admin portal.')
            return redirect('supervisor_dashboard')
        return view_func(request, *args, **kwargs)
    return _wrapped


def supervisor_required(view_func):
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if request.user.is_admin_role:
            messages.info(request, 'Redirected to Admin portal.')
            return redirect('admin_dashboard')
        return view_func(request, *args, **kwargs)
    return _wrapped
