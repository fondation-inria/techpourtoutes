from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect
from django.urls import reverse


def _role_required(role_flag, message):
    """Guards a page reserved to one role, read on the account's flag.

    The page exists for everyone, only its audience is restricted: hence a redirect with an
    explanation rather than the `Http404` that guards access to a single record.
    """

    def decorator(view):
        @wraps(view)
        @login_required
        def wrapper(request, *args, **kwargs):
            if not getattr(request.user, role_flag):
                messages.error(request, message)
                return redirect(reverse("show_account"))
            return view(request, *args, **kwargs)

        return wrapper

    return decorator


pro_required = _role_required("is_pro", "Cette page est réservée aux professionnelles.")
coalition_member_required = _role_required(
    "is_coalition_member",
    "Cette page est réservée aux professionnelles et aux ambassadrices étudiantes.",
)
beneficiary_required = _role_required(
    "is_beneficiary", "Cette page est réservée aux bénéficiaires."
)
training_path_required = _role_required(
    "has_training_path", "Cette page est réservée aux lycéennes et aux étudiantes."
)
