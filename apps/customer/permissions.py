


from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied


def role_in(user, allowed):
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True

    role = getattr(user, "role", "")
    if role in allowed:
        return True

    return user.groups.filter(name__in=allowed).exists()


def role_required(allowed_roles):
    def decorator(view_func):
        @wraps(view_func)
        @login_required
        def wrapper(request, *args, **kwargs):
            if not role_in(request.user, allowed_roles):
                raise PermissionDenied

            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator


customer_add_required = role_required(
    {"Admin", "Accountant", "Cashier"}
)

module_write_required = role_required(
    {"Admin", "Accountant"}
)
