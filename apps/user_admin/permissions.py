from functools import wraps

from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied


def role_required(*roles):
    """Allow only users whose role is one of ``roles``; others get HTTP 403.

    Always pass ``Role`` constants, for example ``role_required(Role.ADMIN)``.
    """

    def decorator(view):
        @wraps(view)
        def wrapper(request, *args, **kwargs):
            if not request.user.is_authenticated:
                return redirect_to_login(request.get_full_path())
            if request.user.role not in roles:
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


class RoleRequiredMixin(LoginRequiredMixin, UserPassesTestMixin):
    """Class-based view version of ``role_required``. Set ``allowed_roles``."""

    allowed_roles = ()

    def test_func(self):
        return self.request.user.role in self.allowed_roles