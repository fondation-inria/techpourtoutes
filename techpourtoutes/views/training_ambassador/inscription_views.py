from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import urlencode

from ...forms import (
    CoalitionEmailForm,
    CoalitionIdentityForm,
    TrainingAmbassadorStudiesForm,
    VerificationCodeForm,
)
from ...models import User
from ...ratelimit import rate_limit
from ...services.beneficiary.upsert_beneficiary import UpsertBeneficiary
from ...services.training_ambassador.create_training_ambassador import CreateTrainingAmbassador
from ...utils.funnel import (
    FunnelSession,
    FunnelSteps,
    StepInterrupt,
    form_validator,
    validate_steps,
)
from ...utils.login_code import CODE_ERROR, log_in_with_code, send_login_code
from ..program_views import register_pending_event_on_sign_up


# Every way in from elsewhere on the site starts over, while the URL it redirects to resumes:
# reloading it keeps her answers.
def new_training_ambassador_inscription_funnel(request):
    if request.user.is_authenticated:
        return redirect(reverse("show_account"))
    funnel = _funnel(request)
    funnel.clear()
    funnel.update(registered_event=request.GET.get("registered_event", ""))
    return redirect(reverse("training_ambassador_inscription_funnel"))


def training_ambassador_inscription_funnel(request):
    if request.user.is_authenticated:
        return redirect(reverse("show_account"))

    # The answers given so far live in the session, so every POST only carries its own screen.
    if request.method != "POST":
        return _resume(request)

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
    except StepInterrupt as interrupt:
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
        validated = validate_steps(request, _FUNNEL, _STEP_VALIDATORS, answers)
    except StepInterrupt as interrupt:
        return interrupt.response
    if not validated["studies"].at_a_partner_school:
        return _render_partner_school_missing(
            request, _may_join_the_program(validated["identity"], validated["studies"])
        )

    result = CreateTrainingAmbassador(
        identity=validated["email"] | validated["identity"], studies_form=validated["studies"]
    )
    if result.failure:
        for error in result.errors:
            messages.error(request, error)
        return _render_step(request, _FUNNEL.last(answers))
    _funnel(request).clear()
    return _render_step(
        request,
        "code",
        email=result.training_ambassador.email,
        registered_event=answers.get("registered_event", ""),
    )


# ------------------- school missing from the partners -------------------


# She may still join the program as a beneficiary, with the studies she gave, which ends her
# sign-up there.
def _handle_program(request):
    funnel = _funnel(request)
    missing = next((step for step in _FUNNEL.steps if step not in funnel.answered), None)
    if missing is not None:
        return _render_lost_progress(request, missing)
    answers = funnel.answers
    try:
        identity = {
            **_STEP_VALIDATORS["email"](request, answers),
            **_STEP_VALIDATORS["identity"](request, answers),
        }
        studies = _STEP_VALIDATORS["studies"](request, answers)
    except StepInterrupt as interrupt:
        return interrupt.response
    if not _may_join_the_program(identity, studies):
        return _render_partner_school_missing(request, may_join_the_program=False)

    result = UpsertBeneficiary(
        beneficiary_data={
            **identity,
            "birth_date": studies.cleaned_data["birth_date"],
            "phone": studies.cleaned_data["phone"],
        },
        training_experience_form=studies,
    )
    if result.failure:
        for error in result.errors:
            messages.error(request, error)
        return _render_partner_school_missing(request, may_join_the_program=True)
    funnel.clear()
    # The beneficiaries' own code screen: she lands where their sign-up does.
    return render(
        request,
        "program/funnels/partials/inscription/steps/code.html",
        {"email": identity["email"], "registered_event": answers.get("registered_event", "")},
    )


def _render_partner_school_missing(request, may_join_the_program):
    return render(
        request,
        "coalition/funnels/partials/training_ambassador_inscription/steps/partner_school_missing.html",
        {
            "funnel_url": reverse("training_ambassador_inscription_funnel"),
            "may_join_the_program": may_join_the_program,
        },
    )


def _may_join_the_program(identity, studies):
    candidate = User(civility=identity["civility"], birth_date=studies.cleaned_data["birth_date"])
    return candidate.qualifies_as_beneficiary


# ------------------- lost progress -------------------

_LOST_PROGRESS = (
    "Votre inscription a expiré ou a été recommencée dans un autre onglet. "
    "Reprenez à partir d'ici."
)


def _require_earlier_steps(request, step):
    funnel = _funnel(request)
    missing = _FUNNEL.missing_before(step, funnel.answered, funnel.answers)
    if missing is not None:
        raise StepInterrupt(_render_lost_progress(request, missing))


def _render_lost_progress(request, step):
    messages.error(request, _LOST_PROGRESS)
    return _render_step(request, step)


# ------------------- login code -------------------

# The code screen says « vous » whoever she is: anyone may post any address there, and must not
# learn whether it is a beneficiary's. Her register only shows once she is logged in.
_RESEND_NOTICE = "Un nouveau code vous a été envoyé par mail."


def _handle_code(request):
    email = request.POST.get("email", "")
    registered_event = request.POST.get("registered_event", "")
    form = VerificationCodeForm(request.POST)
    if form.is_valid() and log_in_with_code(request, email, form.cleaned_data["code"]):
        request.session["show_welcome_modal"] = "training_ambassador"
        register_pending_event_on_sign_up(request, registered_event)
        return HttpResponse(headers={"HX-Redirect": reverse("show_account")})
    messages.error(request, CODE_ERROR)
    return _render_step(request, "code", email=email, registered_event=registered_event)


@rate_limit("RATELIMIT_LOGIN", keys=("email",))
def _handle_resend(request):
    email = request.POST.get("email", "")
    send_login_code(email)
    messages.success(request, _RESEND_NOTICE)
    return _render_step(
        request,
        "code",
        email=email,
        registered_event=request.POST.get("registered_event", ""),
    )


# ------------------- validation -------------------


def _validate_email(request, answers):
    form = CoalitionEmailForm(data=answers)
    if not form.is_valid():
        raise StepInterrupt(_render_step(request, "email", form=form))
    if User.objects.filter(email=form.cleaned_data["email"]).exists():
        raise StepInterrupt(_login_redirect_for_existing_email(request))
    return form.cleaned_data


# Once signed in, she reaches the screen to become one, which tells whether she may: the way
# there is the same for every account, since anyone may post any address.
def _login_redirect_for_existing_email(request):
    messages.error(request, "Un compte existe déjà avec cette adresse mail.")
    params = {
        "back": reverse("new_training_ambassador"),
        "next": reverse("new_training_ambassador_role"),
        "registered_event": _funnel(request).answers.get("registered_event", ""),
    }
    _funnel(request).clear()
    return HttpResponse(headers={"HX-Redirect": f"{reverse('login_request')}?{urlencode(params)}"})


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


# The studies screen hands over its form: it saves her training.
_STEP_VALIDATORS = {
    "email": _validate_email,
    "identity": form_validator("identity", CoalitionIdentityForm, _render_step),
    "studies": form_validator(
        "studies", TrainingAmbassadorStudiesForm, _render_step, hand_over_form=True
    ),
}
