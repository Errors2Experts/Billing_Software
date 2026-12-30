from django.db.models import Q

from .models import User


def find_user(identifier):
    """Find a user by username or email, ignoring upper/lower case."""
    return User.objects.filter(
        Q(username__iexact=identifier) | Q(email__iexact=identifier)
    ).first()
