"""The six-digit code mailed to log in, sent and checked alike by the login screens and by the
code screen ending each inscription funnel."""

from django.contrib.auth import login

from ..mailers import AuthMailer
from ..models import User

CODE_ERROR = "Code invalide ou expiré."


def send_login_code(email):
    """A new code for an active account; an unknown address is told nothing different."""
    user = User.objects.filter(email=email, is_active=True).first()
    if user is not None:
        AuthMailer.login_code(user=user, code=user.issue_login_code())


def log_in_with_code(request, email, code):
    """Logs in the active account of `email` when `code` is its own; None otherwise."""
    user = User.objects.filter(email=email, is_active=True).first()
    if user is None or not user.consume_login_code(code):
        return None
    # required because django-axes is configured
    user.backend = "django.contrib.auth.backends.ModelBackend"
    login(request, user)
    return user
