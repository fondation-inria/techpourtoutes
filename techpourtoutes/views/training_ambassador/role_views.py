from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from ...forms import BeneficiaryTrainingAmbassadorForm
from ...services.training_ambassador.sign_up_as_training_ambassador import (
    SignUpAsTrainingAmbassador,
)
from ...utils.training_ambassador_refusal import refusal_reason


@login_required
def new_training_ambassador_role(request):
    reason = refusal_reason(request.user)
    if reason:
        messages.error(request, reason)
        return redirect(reverse("show_account"))
    phone = request.user.phone
    form = BeneficiaryTrainingAmbassadorForm(initial={"phone": phone.as_national if phone else ""})
    return render(
        request, "program/new_training_ambassador_role.html", _context(form, in_page=True)
    )


@require_POST
@login_required
def create_training_ambassador_role(request):
    """A beneficiary of a partner school, or an ambassador applying again once rejected."""
    reason = refusal_reason(request.user)
    if reason:
        messages.error(request, reason)
        return HttpResponse(headers={"HX-Redirect": reverse("show_account")})
    form = BeneficiaryTrainingAmbassadorForm(data=request.POST)
    if not form.is_valid():
        return render(
            request, "program/partials/training_ambassador_role_step.html", _context(form)
        )
    result = SignUpAsTrainingAmbassador(user=request.user, phone=form.cleaned_data["phone"])
    if result.failure:
        for error in result.errors:
            messages.error(request, error)
    else:
        request.session["show_welcome_modal"] = "training_ambassador"
    return HttpResponse(headers={"HX-Redirect": reverse("show_account")})


# Rendered within the page, the messages are shown by the layout; swapped in, by the step.
def _context(form, in_page=False):
    return {"form": form, "messages_in_layout": in_page}
