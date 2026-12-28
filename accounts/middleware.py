from django.shortcuts import redirect
from django.urls import reverse


class ForcePasswordChangeMiddleware:
    """Redirect users with must_change_password=True to create a new password."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, 'user', None)
        if user and user.is_authenticated and getattr(user, 'must_change_password', False):
            allowed_paths = {
                reverse('force_password_change'),
                reverse('logout'),
            }
            path = request.path
            if path not in allowed_paths and not path.startswith('/static/') and not path.startswith('/media/'):
                return redirect('force_password_change')
        return self.get_response(request)
