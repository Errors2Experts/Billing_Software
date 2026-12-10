
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import User, UserPreference


@receiver(post_save, sender=User)
def create_user_preference(sender, instance, created, raw=False, **kwargs):
    """Create default preferences when a new user is registered."""

    if created and not raw:

        UserPreference.objects.get_or_create(
            user=instance
        )
