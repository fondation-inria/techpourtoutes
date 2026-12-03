from django.contrib import messages
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from techpourtoutes.services.account.soft_delete_user import SoftDeleteUser

from ..decorators import beneficiary_required
from ..forms import (
    BeneficiaryEditUserForm,
    BeneficiaryLegalRepEditForm,
    DestroyUserForm,
    ProEditUserForm,
    UserCommunicationForm,
    UserEmailChangeForm,
    VerificationCodeForm,
)
from ..mailers import AuthMailer
from ..models import LegalRepresentativeAuthorization
from ..ratelimit import rate_limit
from ..services.account.verify_email_change_code import VerifyEmailChangeCode
from ..services.legal_representative_authorization.request_authorization import (
    RequestLegalRepresentativeAuthorization,
)
from ..utils.text import mask_email
from ..utils.training_experience import training_experience_slots


@login_required
def show_account(request):
    context = {
        **_account_context(request),
        "show_welcome_modal": request.session.pop("show_welcome_modal", False),
    }
    return render(request, "account/show_account.html", context)


@require_POST
@login_required
def update_user_communication(request):
    form = UserCommunicationForm(data=request.POST, user=request.user)
    if form.is_valid():
        form.save(request.user)
        _save_profile(request)
    return render(
        request,
        "account/partials/edit_user_communication.html",
        {"user": request.user, "form": form},
    )


@login_required
def show_user(request):
    form = UserCommunicationForm(user=request.user)
    context = {**_account_context(request), "form": form}
    if context["is_beneficiary"]:
        context["training_experience_slots"] = training_experience_slots(
            request.user.training_experiences.all()
        )
    return render(
        request,
        "account/partials/show_user.html",
        context,
    )


@login_required
def show_user_info(request):
    return render(request, "account/partials/show_user_info.html", _account_context(request))


@login_required
def edit_user(request):
    form_class, form_kwarg = _user_form_for(request)
    return _render_user_edit_form(request, form_class(**{form_kwarg: _profile(request)}))


@require_POST
@login_required
def update_user(request):
    form_class, form_kwarg = _user_form_for(request)

    form = form_class(data=request.POST, **{form_kwarg: _profile(request)})
    if not form.is_valid():
        return _render_user_edit_form(request, form)

    form.save(_profile(request))
    return render(request, "account/partials/show_user_info.html", _account_context(request))


@login_required
def show_user_email(request):
    return render(request, "account/partials/edit_user_email.html", {"user": request.user})


@login_required
def edit_user_email(request):
    user = request.user
    return _render_user_email_form(request, user, UserEmailChangeForm(user=user))


@require_POST
@login_required
def create_user_email_change(request):
    user = request.user
    form = UserEmailChangeForm(request.POST, user=user)
    if not form.is_valid():
        return _render_user_email_form(request, user, form)

    AuthMailer.change_email(user=user, code=user.set_email_change_code())
    token = user.issue_email_change_token(form.cleaned_data["email"], "current")
    return HttpResponse(headers={"HX-Redirect": user.update_email_verification_url(token)})


@login_required
def show_user_email_verification(request):
    user = request.user
    token = request.GET.get("token", "")
    payload = user.read_email_change_token(token)
    if payload is None:
        return _reject_expired_email_change(request)
    return _render_user_email_verification(request, user, token, payload, VerificationCodeForm())


@require_POST
@login_required
def update_user_email(request):
    user = request.user
    token = request.POST.get("token", "")
    payload = user.read_email_change_token(token)
    if payload is None:
        return _reject_expired_email_change(request)

    form = VerificationCodeForm(request.POST)
    if form.is_valid():
        result = VerifyEmailChangeCode(user=user, payload=payload, code=form.cleaned_data["code"])
        if result.success:
            if payload["stage"] == "new":
                _save_profile(request)
                messages.success(request, "L'adresse mail a bien été modifiée.")
            return redirect(result.redirect_url)
        form.add_error("code", result.errors[0])
    return _render_user_email_verification(request, user, token, payload, form)


@require_POST
@login_required
@rate_limit("RATELIMIT_EMAIL_CHANGE_RESEND")
def create_user_email_code(request):
    user = request.user
    payload = user.read_email_change_token(request.POST.get("token", ""))
    if payload is None:
        return _reject_expired_email_change(request)

    stage, new_email = payload["stage"], payload["new_email"]
    recipient = new_email if stage == "new" else user.email
    AuthMailer.change_email(user=user, code=user.set_email_change_code(), new_email=recipient)
    messages.success(request, "Un nouveau code a été envoyé par mail.")
    return redirect(
        user.update_email_verification_url(user.issue_email_change_token(new_email, stage))
    )


@login_required
def destroy_user_modal(request):
    form = DestroyUserForm()
    return render(
        request,
        "account/partials/destroy_user_modal.html",
        {"form": form, "is_pro": hasattr(request.user, "pro")},
    )


@require_POST
@login_required
def destroy_user(request):
    form = DestroyUserForm(request.POST)
    if form.is_valid():
        result = SoftDeleteUser(user=request.user)
        if result.failure:
            for error in result.errors:
                messages.error(request, error)
            return render(
                request,
                "account/partials/destroy_user_modal.html",
                {"form": form},
            )
        logout(request)
        messages.success(request, "Le compte a bien été supprimé.")
        return HttpResponse(headers={"HX-Redirect": "/"})
    return render(
        request,
        "account/partials/destroy_user_modal.html",
        {"form": form},
    )


@beneficiary_required
def show_beneficiary_legal_rep(request):
    beneficiary = request.user.beneficiary
    if not beneficiary.is_registered_for_mentoring:
        return _reject_unregistered_legal_rep(request)

    return _render_beneficiary_legal_rep(request, beneficiary)


@beneficiary_required
def edit_beneficiary_legal_rep(request):
    beneficiary = request.user.beneficiary
    if not beneficiary.is_registered_for_mentoring:
        return _reject_unregistered_legal_rep(request)

    if _legal_rep_is_locked(beneficiary):
        return _render_beneficiary_legal_rep(request, beneficiary)

    form = BeneficiaryLegalRepEditForm(
        authorization=beneficiary.legal_representative_authorization
    )
    return _render_beneficiary_legal_rep_form(request, beneficiary, form)


@require_POST
@beneficiary_required
def update_beneficiary_legal_rep(request):
    beneficiary = request.user.beneficiary
    if not beneficiary.is_registered_for_mentoring:
        return _reject_unregistered_legal_rep(request)

    if _legal_rep_is_locked(beneficiary):
        return _render_beneficiary_legal_rep(request, beneficiary)

    form = BeneficiaryLegalRepEditForm(
        data=request.POST, authorization=beneficiary.legal_representative_authorization
    )
    if not form.is_valid():
        return _render_beneficiary_legal_rep_form(request, beneficiary, form)

    if form.has_changed():
        RequestLegalRepresentativeAuthorization(beneficiary=beneficiary, **form.cleaned_data)
    return _render_beneficiary_legal_rep(request, beneficiary)


# --------------------- private ----------------


def _user_form_for(request):
    if hasattr(request.user, "pro"):
        return ProEditUserForm, "pro"
    return BeneficiaryEditUserForm, "beneficiary"


def _render_user_edit_form(request, form):
    return render(
        request, "account/partials/edit_user.html", {**_account_context(request), "form": form}
    )


def _render_user_email_form(request, user, form):
    return render(
        request,
        "account/partials/edit_user_email.html",
        {"form": form, "user": user, "editing": True},
    )


def _reject_expired_email_change(request):
    messages.error(
        request,
        "La demande de changement d'adresse a expiré. Veuillez recommencer.",
    )
    return redirect("show_account")


def _legal_rep_is_locked(beneficiary):
    """Only a request still pending can be corrected: a signed one is a proof."""
    return (
        not beneficiary.has_legal_representative_authorization
        or beneficiary.legal_representative_authorization.status
        == LegalRepresentativeAuthorization.Status.SIGNED
    )


def _reject_unregistered_legal_rep(request):
    messages.info(request, "Tu n'es pas encore inscrite au programme de mentorat.")
    return redirect("show_account")


def _render_beneficiary_legal_rep(request, beneficiary):
    return render(
        request,
        "account/partials/show_beneficiary_legal_rep.html",
        {"beneficiary": beneficiary},
    )


def _render_beneficiary_legal_rep_form(request, beneficiary, form):
    return render(
        request,
        "account/partials/edit_beneficiary_legal_rep.html",
        {"form": form, "beneficiary": beneficiary},
    )


def _render_user_email_verification(request, user, token, payload, form):
    recipient = user.email if payload["stage"] == "current" else payload["new_email"]
    return render(
        request,
        "account/show_user_email_verification.html",
        {
            "form": form,
            "token": token,
            "stage": payload["stage"],
            "masked_recipient": mask_email(recipient),
        },
    )


def _account_context(request):
    """Her account, and the profile of each role she holds."""
    pro = getattr(request.user, "pro", None)
    beneficiary = getattr(request.user, "beneficiary", None)
    return {
        "user": request.user,
        "pro": pro,
        "beneficiary": beneficiary,
        "is_pro": pro is not None,
        "is_beneficiary": beneficiary is not None,
    }


def _profile(request):
    return getattr(request.user, "pro", None) or getattr(request.user, "beneficiary", None)


def _save_profile(request):
    """Once her account changed: Brevo hears of it through her role's profile, saved with it."""
    if profile := _profile(request):
        profile.save()
