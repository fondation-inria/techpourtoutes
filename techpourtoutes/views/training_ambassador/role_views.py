from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from ...decorators import beneficiary_required
from ...forms import BeneficiaryTrainingAmbassadorForm
from ...services.training_ambassador.sign_up_as_training_ambassador import (
    SignUpAsTrainingAmbassador,
)
from ...utils.training_ambassador_refusal import refusal_reason
from ..beneficiary_views import relay_errors


@login_required
def new_training_ambassador_role(request):
    reason = refusal_reason(request.user)
    if reason:
        messages.error(request, reason)
        return redirect(reverse("show_account"))
    phone = request.user.phone
    form = BeneficiaryTrainingAmbassadorForm(initial={"phone": phone.as_national if phone else ""})
    return render(
        request, "beneficiary/new_training_ambassador_role.html", _context(form, in_page=True)
    )


@require_POST
@beneficiary_required
def create_training_ambassador_role(request):
    form = BeneficiaryTrainingAmbassadorForm(data=request.POST)
    if not form.is_valid():
        return render(
            request, "beneficiary/partials/training_ambassador_role_step.html", _context(form)
        )
    result = SignUpAsTrainingAmbassador(user=request.user, phone=form.cleaned_data["phone"])
    if result.failure:
        relay_errors(request, result)
    else:
        request.session["show_welcome_modal"] = "training_ambassador"
    return HttpResponse(headers={"HX-Redirect": reverse("show_account")})


# Rendered within the page, the messages are shown by the layout; swapped in, by the step.
def _context(form, in_page=False):
    return {"form": form, "messages_in_layout": in_page}
