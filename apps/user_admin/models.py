from django.conf import settings
from django.contrib.auth.models import AbstractUser
from django.db import models


# Create your models here.

class User(AbstractUser):
    email = models.EmailField("email address", unique=True)
    phone = models.CharField(max_length=15, unique=True, null=True, blank=True)

    REQUIRED_FIELDS = ["email"]

    def save(self, *args, **kwargs):

        self.phone = self.phone or None
        super().save(*args, **kwargs)

    def __str__(self):
        return self.get_full_name() or self.username

class UserPreference(models.Model):
    class Language(models.TextChoices):
        ENGLISH = "en", "English"
        TAMIL = "ta", "Tamil"

    class Theme(models.TextChoices):
        LIGHT = "light", "Light"
        DARK = "dark", "DARK"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, 
                                on_delete=models.CASCADE,
                                related_name="preference")     
    language = models.CharField(max_length=2, choices=Language.choices, default=Language.ENGLISH) 
    theme = models.CharField(max_length=5, choices=Theme.choices, default=Theme.LIGHT)

    def __str__(self):
        return f"Preference of {self.user}"


        

