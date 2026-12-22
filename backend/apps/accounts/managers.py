"""User manager: logs in by email, not username."""
from django.contrib.auth.base_user import BaseUserManager


class UserManager(BaseUserManager):
    """Creates users whose unique identifier is their email address."""

    use_in_migrations = True

    def _create_user(self, email, password, **extra):
        if not email:
            raise ValueError("Email is required.")
        email = self.normalize_email(email).lower()
        user = self.model(email=email, **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        """Normal sign-up. Role defaults to customer."""
        extra.setdefault("role", self.model.Role.CUSTOMER)
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._create_user(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        """Used by `manage.py createsuperuser`. This is the only way to make an admin."""
        extra["role"] = self.model.Role.ADMIN
        extra["is_staff"] = True
        extra["is_superuser"] = True
        return self._create_user(email, password, **extra)
