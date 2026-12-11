
from .models import AuditLog


class Action:

    LOGIN = "LOGIN"
    LOGOUT = "LOGOUT"
    LOGIN_FAILED = "LOGIN_FAILED"
    LOGIN_BLOCKED = "LOGIN_BLOCKED"
    ACCOUNT_LOCKED = "ACCOUNT_LOCKED"

    PASSWORD_CHANGED = "PASSWORD_CHANGED"
    PASSWORD_RESET = "PASSWORD_RESET"

    CREATE = "CREATE"
    UPDATE = "UPDATE"
    DELETE = "DELETE"

    ACTIVATE = "ACTIVATE"
    DEACTIVATE = "DEACTIVATE"

    SETTINGS_UPDATED = "SETTINGS_UPDATED"

    BACKUP = "BACKUP"
    RESTORE = "RESTORE"


def get_client_ip(request):

    if request is None:
        return None

    return request.META.get("REMOTE_ADDR")


def log_action(
    action,
    module,
    *,
    request=None,
    user=None,
    obj=None,
    details=None,
):

    if user is None and request:
        request_user = getattr(request, "user", None)

        if request_user and request_user.is_authenticated:
            user = request_user

    return AuditLog.objects.create(
        user=user,
        username=user.username if user else "",
        action=action,
        module=module,
        object_type=obj.__class__.__name__ if obj else "",
        object_id=str(obj.pk) if obj else "",
        details=details or {},
        ip_address=get_client_ip(request),
    )
