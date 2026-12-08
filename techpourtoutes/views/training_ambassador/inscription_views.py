from django.contrib import messages
from django.contrib.auth import login
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode

from ...forms import (
    CoalitionEmailForm,
    CoalitionIdentityForm,
    TrainingAmbassadorProgramForm,
    TrainingAmbassadorStudiesForm,
    VerificationCodeForm,
)
from ...mailers import AuthMailer
from ...models import User
from ...ratelimit import rate_limit
from ...services.beneficiary.upsert_beneficiary import UpsertBeneficiary
from ...services.training_ambassador.create_training_ambassador import CreateTrainingAmbassador
from ...utils.funnel import FunnelSession, FunnelSteps
from ..beneficiary_views import relay_errors


# Every way in from elsewhere on the site starts over, while the URL it redirects to resumes:
# reloading it keeps her answers.
def new_training_ambassador_inscription_funnel(request):
    if request.user.is_authenticated:
        return redirect(reverse("show_account"))
    _funnel(request).clear()
    return redirect(reverse("training_ambassador_inscription_funnel"))


def training_ambassador_inscription_funnel(request):
    if request.user.is_authenticated:
        return redirect(reverse("show_account"))

    # The answers given so far live in the session, so every POST only carries its own screen.
    if request.method != "POST":
        return _resume(request)

    # The studies screen's way out when her school is missing from the partners.
    if request.POST.get("partner_school_missing"):
        return _handle_partner_school_missing(request)

    handlers = {
        "back": _handle_back,
        "code": _handle_code,
        "resend": _handle_resend,
        "program": _handle_program,
    }
    handler = handlers.get(request.POST.get("action"), _advance)
    return handler(request)


# ------------------- actions -------------------


def _funnel(request):
    return FunnelSession(request, "training_ambassador_inscription_funnel")


def _resume(request):
    step = _funnel(request).current_step or _FUNNEL.first
    return render(
        request,
        "coalition/funnels/training_ambassador_inscription_funnel.html",
        {**_step_context(request, step), "messages_in_layout": True},
    )


def _advance(request):
    # Each step validates its own answers and is saved only once valid.
    step = request.POST.get("action")
    if step not in _STEP_VALIDATORS:
        step = _FUNNEL.first
    try:
        _require_earlier_steps(request, step)
        _STEP_VALIDATORS[step](request, _funnel(request).answers_with(step, request.POST))
    except _StepInterrupt as interrupt:
        return interrupt.response
    _funnel(request).save_step(step, request.POST)
    return _continue_after(request, step)


def _handle_back(request):
    funnel = _funnel(request)
    if funnel.current_step is None:
        return _render_lost_progress(request, _FUNNEL.first)
    # A dead end is no screen of the funnel: back from it is the screen it left.
    if request.POST.get("dead_end"):
        return _render_step(request, funnel.current_step)
    return _render_step(request, _FUNNEL.previous(funnel.current_step, funnel.answers))


# Once the last screen is answered, the account is created.
def _continue_after(request, step):
    following = _FUNNEL.next(step, _funnel(request).answers)
    if following is None:
        return _create_training_ambassador(request)
    return _render_step(request, following)


def _create_training_ambassador(request):
    answers = _funnel(request).answers
    try:
        validated = {
            step: _STEP_VALIDATORS[step](request, answers) for step in _FUNNEL.active(answers)
        }
    except _StepInterrupt as interrupt:
        return interrupt.response

    result = CreateTrainingAmbassador(
        identity=validated["email"] | validated["identity"], studies_form=validated["studies"]
    )
    if result.failure:
        relay_errors(request, result)
        return _render_step(request, _FUNNEL.last(answers))
    _funnel(request).clear()
    return _render_code_step(request, result.training_ambassador.email, result.training_ambassador)


# ------------------- school missing from the partners -------------------


# Her civility and her birth date say whether the program is open to her, so the rest of the
# screen may stay unanswered; a man is not even asked his birth date.
def _handle_partner_school_missing(request):
    try:
        _require_earlier_steps(request, "studies")
    except _StepInterrupt as interrupt:
        return interrupt.response
    answers = _funnel(request).answers_with("studies", request.POST)
    if answers.get("civility") == User.Civility.MADAME:
        form = TrainingAmbassadorStudiesForm(data=answers)
        if form.validate_birth_date_alone() is None:
            return _render_step(request, "studies", form=form)
    _funnel(request).save_step("studies", request.POST)
    return _render_partner_school_missing(request)


# She may still join the program as a beneficiary, with her training searched anew in the whole
# catalogue, which ends her sign-up there.
def _handle_program(request):
    funnel = _funnel(request)
    missing = next((step for step in _FUNNEL.steps if step not in funnel.answered), None)
    if missing is not None:
        return _render_lost_progress(request, missing)
    answers = funnel.answers_with("program", request.POST)
    birth_date = _program_birth_date(answers)
    if birth_date is None:
        return _render_partner_school_missing(request)
    try:
        identity = _validate_email(request, answers) | _validate_identity(request, answers)
    except _StepInterrupt as interrupt:
        return interrupt.response
    form = TrainingAmbassadorProgramForm(data=answers)
    if not form.is_valid():
        return _render_partner_school_missing(request, form)

    result = UpsertBeneficiary(
        beneficiary_data={
            **identity,
            "birth_date": birth_date,
            "phone": form.cleaned_data["phone"],
        },
        training_experience_form=form,
    )
    if result.failure:
        relay_errors(request, result)
        return _render_partner_school_missing(request, form)
    funnel.clear()
    # The beneficiaries' own code screen: she lands where their sign-up does.
    return render(
        request,
        "beneficiary/funnels/partials/inscription/steps/code.html",
        {"email": identity["email"]},
    )


def _render_partner_school_missing(request, form=None):
    answers = _funnel(request).answers
    context = {
        "funnel_url": reverse("training_ambassador_inscription_funnel"),
        "may_join_the_program": _program_birth_date(answers) is not None,
    }
    if context["may_join_the_program"]:
        context["form"] = form or TrainingAmbassadorProgramForm(initial=answers)
        context["asks_again"] = _left_blank_by_her_studies(answers)
    return render(
        request,
        "coalition/funnels/partials/training_ambassador_inscription/steps/partner_school_missing.html",
        context,
    )


# What her studies screen left blank, or wrong, is asked again: decided on the answers it saved,
# so that a field she fills here stays shown when the screen comes back with another error.
def _left_blank_by_her_studies(answers):
    form = TrainingAmbassadorProgramForm(data=answers)
    form.is_valid()
    return [name for name in ("level", "phone") if not answers.get(name) or name in form.errors]


# Her birth date, when it lets her join the program with her civility.
def _program_birth_date(answers):
    birth_date = TrainingAmbassadorStudiesForm(data=answers).validate_birth_date_alone()
    if birth_date is None:
        return None
    candidate = User(civility=answers.get("civility", ""), birth_date=birth_date)
    return birth_date if candidate.qualifies_as_beneficiary else None


# ------------------- lost progress -------------------

_LOST_PROGRESS = (
    "Votre inscription a expiré ou a été recommencée dans un autre onglet. "
    "Reprenez à partir d'ici."
)


# A screen only counts once every screen before it has been answered: the session may have
# expired, or been started over from another tab, since that screen was displayed.
def _require_earlier_steps(request, step):
    funnel = _funnel(request)
    missing = _FUNNEL.missing_before(step, funnel.answered, funnel.answers)
    if missing is not None:
        raise _StepInterrupt(_render_lost_progress(request, missing))


def _render_lost_progress(request, step):
    messages.error(request, _LOST_PROGRESS)
    return _render_step(request, step)


# ------------------- login code -------------------

_CODE_ERROR = "Code invalide ou expiré."


def _handle_code(request):
    email = request.POST.get("email", "")
    user = User.objects.filter(email=email, is_active=True).first()
    form = VerificationCodeForm(request.POST)
    if form.is_valid() and user is not None and user.consume_login_code(form.cleaned_data["code"]):
        # required because django-axes is configured
        user.backend = "django.contrib.auth.backends.ModelBackend"
        login(request, user)
        request.session["show_welcome_modal"] = "training_ambassador"
        return HttpResponse(headers={"HX-Redirect": reverse("show_account")})
    messages.error(request, _CODE_ERROR)
    return _render_code_step(request, email, user)


@rate_limit("RATELIMIT_LOGIN", keys=("email",))
def _handle_resend(request):
    email = request.POST.get("email", "")
    user = User.objects.filter(email=email, is_active=True).first()
    if user is not None:
        AuthMailer.login_code(user=user, code=user.issue_login_code())
    messages.success(request, _resend_notice(user))
    return _render_code_step(request, email, user)


# Once her account exists, the funnel speaks to her as the site will: « tu » if she joined the
# club too. An unknown address keeps the « vous » of the screens before.
def _render_code_step(request, email, user):
    is_beneficiary = user is not None and user.is_beneficiary
    return _render_step(request, "code", email=email, is_beneficiary=is_beneficiary)


def _resend_notice(user):
    if user is not None and user.is_beneficiary:
        return "Un nouveau code t'a été envoyé par mail."
    return "Un nouveau code vous a été envoyé par mail."


# ------------------- validation -------------------


class _StepInterrupt(Exception):
    # Raised by a step validator to short-circuit with a ready-made response: a re-render with
    # errors, or a login redirect for an existing email.
    def __init__(self, response):
        self.response = response


def _validate_email(request, answers):
    form = CoalitionEmailForm(data=answers)
    if not form.is_valid():
        raise _StepInterrupt(_render_step(request, "email", form=form))
    existing_user = User.objects.filter(email=form.cleaned_data["email"]).first()
    if existing_user is not None:
        raise _StepInterrupt(_login_redirect_for_existing_email(request, existing_user))
    return form.cleaned_data


def _validate_identity(request, answers):
    form = CoalitionIdentityForm(data=answers)
    if not form.is_valid():
        raise _StepInterrupt(_render_step(request, "identity", form=form))
    return form.cleaned_data


# The studies screen hands over its form: it saves her training.
def _validate_studies(request, answers):
    form = TrainingAmbassadorStudiesForm(data=answers)
    if not form.is_valid():
        raise _StepInterrupt(_render_step(request, "studies", form=form))
    return form


# A beneficiary who may represent her school finds the screen to do so once signed in.
def _login_redirect_for_existing_email(request, user):
    messages.error(request, "Un compte existe déjà avec cette adresse mail.")
    next_url = reverse(
        "new_training_ambassador_role" if user.may_become_training_ambassador else "show_account"
    )
    params = {"back": reverse("new_training_ambassador"), "next": next_url}
    _funnel(request).clear()
    return HttpResponse(headers={"HX-Redirect": f"{reverse('login_request')}?{urlencode(params)}"})


_STEP_VALIDATORS = {
    "email": _validate_email,
    "identity": _validate_identity,
    "studies": _validate_studies,
}

_FUNNEL = FunnelSteps(("email", "identity", "studies"))


# ------------------- rendering -------------------

_STEP_FORMS = {
    "email": CoalitionEmailForm,
    "identity": CoalitionIdentityForm,
    "studies": TrainingAmbassadorStudiesForm,
}


def _render_step(request, step, *, form=None, **extra):
    if step in _FUNNEL.steps:
        _funnel(request).current_step = step
    context = _step_context(request, step, form, **extra)
    return render(request, context["step_template"], context)


def _step_context(request, step, form=None, **extra):
    data = _funnel(request).answers
    context = {
        "step": step,
        "step_template": (
            f"coalition/funnels/partials/training_ambassador_inscription/steps/{step}.html"
        ),
        "progress": _FUNNEL.progress(step, data),
        "funnel_url": reverse("training_ambassador_inscription_funnel"),
        **extra,
    }
    if step in _STEP_FORMS:
        context["form"] = form or _STEP_FORMS[step](initial=data)
    return context
