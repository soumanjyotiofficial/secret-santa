from django.contrib.auth import get_user_model
from django.contrib.auth.backends import ModelBackend
from django.db.models import Q


class EmailOrUsernameBackend(ModelBackend):
    """CustomUser logs in by email (USERNAME_FIELD), but the login form asks for a
    username too. Accept either so both work."""

    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None or password is None:
            return None
        User = get_user_model()
        user = User.objects.filter(Q(email__iexact=username) | Q(username__iexact=username)).first()
        if user and user.check_password(password) and self.user_can_authenticate(user):
            return user
        # Run the hasher anyway so response time doesn't reveal whether the account exists.
        User().set_password(password)
        return None
