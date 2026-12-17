from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404, HttpResponse, HttpResponseForbidden
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from ..decorators import training_path_required
from ..forms import TrainingExperienceForm
from ..models import TrainingExperience
from ..utils.missing_record import report_missing_record
from ..utils.training_experience import training_experience_insertion_anchor


@training_path_required
def new_training_experience(request):
    return _render_training_experience_form(request, user=request.user, experience=None)


@require_POST
@training_path_required
def create_training_experience(request):
    return _submit_training_experience(request, user=request.user, experience=None)


@login_required
def edit_training_experience(request, pk):
    return _render_training_experience_form(
        request, user=None, experience=_get_training_experience(request, pk)
    )


@require_POST
@login_required
def update_training_experience(request, pk):
    return _submit_training_experience(
        request, user=None, experience=_get_training_experience(request, pk)
    )


@login_required
def show_training_experience(request, pk):
    experience = _get_training_experience(request, pk)
    return _render_training_experience_item(request, experience)


@require_POST
@login_required
def destroy_training_experience(request, pk):
    experience = _get_training_experience(request, pk)
    if experience.is_current_school_year:
        return HttpResponseForbidden()
    rejection = _reject_last_training_experience(request, experience)
    if rejection:
        return rejection
    experience.delete()
    return HttpResponse()


# --------------------- private ----------------


def _render_training_experience_item(request, experience, oob_swap=None):
    return render(
        request,
        "account/partials/show_training_experience.html",
        {"experience": experience, "oob_swap": oob_swap},
    )


def _training_experience_oob_swap(experience):
    anchor = training_experience_insertion_anchor(
        experience.user, experience.start_date, exclude_pk=experience.pk
    )
    if anchor is None:
        return "beforeend:#training-experiences"
    return f"beforebegin:#training-experience-{anchor}"


def _get_training_experience(request, pk):
    if not request.user.has_training_path:
        raise Http404
    return get_object_or_404(request.user.training_experiences, pk=pk)


def _training_experience_form(request, user, experience, data=None):
    return TrainingExperienceForm(
        data=data,
        user=user,
        experience=experience,
        current_year=request.GET.get("current_year") == "true",
    )


def _render_training_experience_form(request, user, experience, form=None):
    return render(
        request,
        "account/partials/edit_training_experience.html",
        {
            "form": form or _training_experience_form(request, user, experience),
            "experience": experience,
        },
    )


def _submit_training_experience(request, user, experience):
    form = _training_experience_form(request, user, experience, request.POST)
    if not form.is_valid():
        return _render_training_experience_form(request, user, experience, form)
    return _save_training_experience(request, form, user, experience)


def _save_training_experience(request, form, user, experience):
    if form.cleaned_data.get("not_enrolled"):
        if experience is not None:
            rejection = _reject_last_training_experience(request, experience)
            if rejection:
                return rejection
            experience.delete()
        return _render_training_experience_item(request, experience=None)
    saved = form.save(experience or TrainingExperience(user=user))
    report_missing_record(form, saved.user)
    return _render_training_experience_item(
        request, saved, oob_swap=_training_experience_oob_swap(saved)
    )


def _reject_last_training_experience(request, experience):
    if _has_other_training_experience(experience):
        return None
    messages.error(request, "Au moins une formation doit être renseignée.")
    return HttpResponse(headers={"HX-Redirect": reverse("show_account")})


def _has_other_training_experience(experience):
    return experience.user.training_experiences.exclude(pk=experience.pk).exists()
