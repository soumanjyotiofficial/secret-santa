from django.db import models
from django.contrib.auth.models import (
    AbstractBaseUser,
    PermissionsMixin,
    BaseUserManager
)


class CustomUserManager(BaseUserManager):
    """Manager for CustomUser with helper methods for different roles."""

    def _create_user(self, username, email, password=None, **extra_fields):
        if not username:
            raise ValueError("Username is required")
        if not email:
            raise ValueError("Email is required")

        email = self.normalize_email(email)
        user = self.model(username=username, email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, username, email, password=None, **extra_fields):
        extra_fields.setdefault("is_active", True)
        return self._create_user(username, email, password, **extra_fields)

    def create_superuser(self, username, email, password=None, **extra_fields):
        extra_fields.update({

            "is_staff": True,
            "is_superuser": True,
            "is_active": True,
        })
        return self._create_user(username, email, password, **extra_fields)

    def create_staff(self, username, email, password=None, **extra_fields):
        extra_fields.update({

            "is_staff": True,
            "is_superuser": False,
            "is_active": True,
        })
        return self._create_user(username, email, password, **extra_fields)




class CustomUser(AbstractBaseUser, PermissionsMixin):
    """Custom user model with role-based control."""


    # Required fields
    username = models.CharField(max_length=55, unique=True)
    email = models.EmailField(unique=True)
    password = models.CharField(max_length=128)

    # Role control

    is_representative = models.BooleanField(default=False)
    is_staff = models.BooleanField(default=False)
    is_superuser = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True)
    # Optional profile fields
    first_name = models.CharField(max_length=50, blank=True)
    last_name = models.CharField(max_length=50, blank=True,)
    phone_number = models.CharField(max_length=15, blank=True)

    date_joined = models.DateTimeField(auto_now_add=True)
    last_login = models.DateTimeField(blank=True, null=True)

    objects = CustomUserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    def __str__(self):
        return f"{self.username}"

    @property
    def display_name(self):
        full = f"{self.first_name} {self.last_name}".strip()
        return full or self.username

    @property
    def has_joined(self):
        """Employees added from an upload start without a password until they accept the invite."""
        return self.has_usable_password()
