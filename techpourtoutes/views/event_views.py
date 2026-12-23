from urllib.parse import urlencode

from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Q
from django.http import Http404, HttpResponse, JsonResponse, QueryDict
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from ..decorators import beneficiary_required, pro_required
from ..forms import (
    EventDetailsForm,
    EventLocationForm,
    EventSubcategoryForm,
    ProAdditionalInformationForm,
)
from ..forms.event.details_form import IMAGE_CONTENT_TYPES, IMAGE_MAX_SIZE, IMAGE_PREFIX
from ..models import Event, EventRegistration, SavedEvent
from ..services.event.create_event import CreateEvent
from ..services.event.update_event import UpdateEvent
from ..services.storage.create_presigned_upload import TOO_LARGE, CreatePresignedUpload
from ..utils.urls import safe_url
from .program_views import EVENTS_PER_PAGE

# The funnel steps in order — the single source of truth navigation is derived from.
_STEPS = ("subcategory", "details", "location")

_STEP_FORMS = {
    "subcategory": EventSubcategoryForm,
    "details": EventDetailsForm,
    "location": EventLocationForm,
}

# Never carried forward: they steer the funnel, they are not answers.
_CONTROL_FIELDS = {"action", "to", "csrfmiddlewaretoken", "q", "confirmed"}

# Answers holding several values: every other one is read as a single value.
_MULTIPLE_ANSWERS = {"target_roles"}

_BENEFICIARY_STATUSES = {"registered": "Je participe", "saved": "Enregistré"}

_ADDITIONAL_INFORMATION_STEP = (
    "coalition/funnels/partials/pro_inscription/steps/additional_information.html"
)


@beneficiary_required
def index_beneficiary_events(request):
    ticked_statuses = [
        status for status in request.GET.getlist("status") if status in _BENEFICIARY_STATUSES
    ]
    events = (
        Event.objects.approved()
        .upcoming()
        .annotate(
            registered=Exists(
                EventRegistration.objects.filter(event=OuterRef("pk"), user=request.user)
            ),
            saved=Exists(
                SavedEvent.objects.filter(event=OuterRef("pk"), beneficiary=request.user)
            ),
        )
    )
    query = request.GET.copy()
    query.pop("page", None)
    return render(
        request,
        "program/index_beneficiary_events.html",
        {
            "events": Paginator(
                events.filter(_having_statuses(ticked_statuses or _BENEFICIARY_STATUSES)),
                EVENTS_PER_PAGE,
            ).get_page(request.GET.get("page")),
            "statuses": _BENEFICIARY_STATUSES.items(),
            "ticked_statuses": ticked_statuses,
            "query": query.urlencode(),
            "show_welcome_modal": request.session.pop("show_welcome_modal", False),
        },
    )


@pro_required
def index_pro_events(request):
    events = request.user.events
    return render(
        request,
        "coalition/index_pro_events.html",
        {
            "upcoming_events": events.approved().upcoming(),
            "pending_events": events.pending(),
            "past_events": events.approved().past().order_by("-start_date", "-start_time"),
            "show_welcome_modal": request.session.pop("show_welcome_modal", False),
        },
    )


@pro_required
def new_event(request):
    """Renders `event_funnel.html` ;
    nothing is persisted until the last screen: the answers travel as hidden inputs."""
    if not request.user.structure_type:
        return _complete_profile_first(request)
    return _render(request, "coalition/funnels/event_funnel.html", _STEPS[0], QueryDict())


@pro_required
def edit_pro_additional_information(request):
    """Asks what her profile still lacks before she proposes or edits an event."""
    form = ProAdditionalInformationForm(pro=request.user)
    return _render_additional_information(
        request, "coalition/funnels/edit_pro_additional_information.html", form
    )


@require_POST
@pro_required
def update_pro_additional_information(request):
    pro = request.user
    form = ProAdditionalInformationForm(data=request.POST, pro=pro)
    if not form.is_valid():
        return _render_additional_information(request, _ADDITIONAL_INFORMATION_STEP, form)
    form.save(pro)
    return HttpResponse(headers={"HX-Redirect": _next_page(request) or reverse("new_event")})


@pro_required
def edit_event(request, pk):
    """Renders `event_funnel.html`, opened on the answers the event already holds ;
    nothing is persisted until the last screen: the answers travel as hidden inputs."""
    event = get_object_or_404(request.user.events, pk=pk)
    if not request.user.structure_type:
        return _complete_profile_first(request)
    answers = _answers_from(event)
    back = safe_url(request, request.GET.get("back", ""))
    if back:
        answers["back"] = back
    return _render(
        request,
        "coalition/funnels/event_funnel.html",
        _STEPS[0],
        answers,
        quit_url=_show_event_url(event, back),
    )


@require_POST
@pro_required
def create_event(request):
    """Every screen of the creation funnel posts here: it moves one step on, one step back,
    or writes the event."""
    handlers = {"back": _handle_back, _STEPS[-1]: _create}
    return handlers.get(request.POST.get("action"), _advance)(request)


@require_POST
@pro_required
def update_event(request):
    """Every screen of the edit funnel posts here: it moves one step on, one step back,
    or writes the event."""
    handlers = {"back": _handle_back, _STEPS[-1]: _update}
    return handlers.get(request.POST.get("action"), _advance)(request)


@require_POST
@pro_required
def create_event_image_upload(request):
    """Signs the PUT the details screen sends its visual with, straight to the bucket: the
    funnel then only carries `key` back — the name the storage knows the file by, which the
    signed URL may prefix with the bucket's location."""
    result = CreatePresignedUpload(
        storage_alias="public",
        prefix=IMAGE_PREFIX,
        content_type=request.POST.get("content_type", ""),
        content_length=_content_length(request),
        allowed_content_types=IMAGE_CONTENT_TYPES,
        max_size=IMAGE_MAX_SIZE,
    )
    if result.failure:
        return JsonResponse({"error": _image_upload_error(result)}, status=400)
    return JsonResponse({"url": result.url, "headers": result.headers, "key": result.key})


# ------------------- private -------------------


def _having_statuses(statuses):
    """Each status names an annotation: an event holding any of the ticked ones is kept."""
    match = Q()
    for status in statuses:
        match |= Q(**{status: True})
    return match


def _complete_profile_first(request):
    """The team told about her event follows her type of structure: she gives it first, then
    goes on to the page she asked for."""
    query = urlencode({"next": request.get_full_path()})
    return redirect(f"{reverse('edit_pro_additional_information')}?{query}")


def _next_page(request):
    return safe_url(request, request.GET.get("next", ""))


def _render_additional_information(request, template, form):
    funnel_url = reverse("update_pro_additional_information")
    if next_page := _next_page(request):
        funnel_url = f"{funnel_url}?{urlencode({'next': next_page})}"
    return render(
        request,
        template,
        {
            "form": form,
            "step_template": _ADDITIONAL_INFORMATION_STEP,
            "funnel_url": funnel_url,
            "back_url": reverse("show_account"),
            "submit_label": "Continuer",
        },
    )


def _content_length(request):
    content_length = request.POST.get("content_length", "")
    return int(content_length) if content_length.isdigit() else 0


def _image_upload_error(result):
    if result.errors == [TOO_LARGE]:
        return "Ce visuel est trop lourd : essayez avec une autre image."
    return "Ce format n'est pas accepté : importez une image JPG, PNG ou WebP."


class _StepInterrupt(Exception):
    """Raised by a step validator to short-circuit with a ready-made response."""

    def __init__(self, response):
        self.response = response


def _advance(request):
    step = request.POST.get("action")
    if step not in _STEP_FORMS:
        step = _STEPS[0]
    try:
        _validate(request, step)
    except _StepInterrupt as interrupt:
        return interrupt.response
    return _render_step(request, _next_step(step))


def _handle_back(request):
    return _render_step(request, _previous_step(request.POST.get("to")))


def _create(request):
    """The new funnel's last screen: the user is told its event now awaits validation — or,
    if he has publishing rights, that it is already online."""
    try:
        forms = _validated_answers(request)
    except _StepInterrupt as interrupt:
        return interrupt.response

    result = CreateEvent(pro=request.user, forms=forms)
    return render(
        request, "coalition/funnels/partials/event/submitted.html", {"event": result.event}
    )


def _update(request):
    """The edit funnel's last screen: the user lands back on the event, updated."""
    try:
        forms = _validated_answers(request)
    except _StepInterrupt as interrupt:
        return interrupt.response

    event = _event_being_edited(request)
    if _needs_confirmation(event, request):
        return _render_step(request, _STEPS[-1], form=forms[-1], confirming=True)

    UpdateEvent(event=event, forms=forms)
    messages.success(request, "Votre événement a bien été modifié.")
    back = safe_url(request, request.POST.get("back", ""))
    return HttpResponse(headers={"HX-Redirect": _show_event_url(event, back)})


def _show_event_url(event, back):
    url = reverse("show_event", args=[event.slug])
    return f"{url}?{urlencode({'back': back or reverse('index_pro_events')})}"


def _validated_answers(request):
    """The client can't be trusted, so the whole payload is replayed through every step's form.
    On the first failure she is sent back to that screen."""
    return tuple(_validate(request, step) for step in _STEPS)


def _event_being_edited(request):
    try:
        return request.user.events.get(pk=request.POST.get("event", ""))
    except Event.DoesNotExist, ValidationError:
        raise Http404


def _needs_confirmation(event, request):
    """A published event has an audience: she is warned her changes will be mailed out to it.
    One still awaiting validation was never seen by anyone, so it is saved straight away."""
    return event.status == Event.Status.APPROVED and not request.POST.get("confirmed")


def _validate(request, step):
    form = _step_form(request, step, data=request.POST)
    if not form.is_valid():
        raise _StepInterrupt(_render_step(request, step, form=form))
    return form


def _answers_from(event):
    answers = QueryDict(mutable=True)
    answers["event"] = str(event.pk)
    for form_class in _STEP_FORMS.values():
        for name, value in form_class(event=event).initial.items():
            answers.setlist(name, value if name in _MULTIPLE_ANSWERS else [value])
    return answers


def _step_form(request, step, **kwargs):
    """The first screen lets an event moderator choose whom it is for; the last then asks no
    registration link of an event for some only: they register on the platform."""
    if step == "subcategory":
        kwargs["user"] = request.user
    if step == "location":
        kwargs["targeted"] = (
            request.user.is_event_moderator
            and request.POST.get("audience") == Event.Audience.TARGETED
        )
    return _STEP_FORMS[step](**kwargs)


def _render_step(request, step, *, form=None, confirming=False):
    partial = f"coalition/funnels/partials/event/{step}.html"
    return _render(request, partial, step, request.POST, form=form, confirming=confirming)


def _render(request, template, step, answers, *, form=None, confirming=False, quit_url=""):
    editing = bool(answers.get("event"))
    return render(
        request,
        template,
        {
            "step": step,
            "form": form or _step_form(request, step, initial=_initial(request, answers)),
            "carried": _carried(answers, step),
            "previous_step": _previous_step(step),
            "confirming": confirming,
            "editing": editing,
            "category_color": Event(subcategory=answers.get("subcategory", "")).category_color,
            "funnel_url": reverse("update_event" if editing else "create_event"),
            "quit_url": quit_url or reverse("show_account"),
        },
    )


def _initial(request, answers):
    """The organizer is only suggested until she has seen the details screen: from then on her
    answer is carried with the others, even left blank."""
    return {"organizer": request.user.default_event_organizer} | {
        name: answers.getlist(name) if name in _MULTIPLE_ANSWERS else answers.get(name)
        for name in answers
    }


def _carried(answers, step):
    """What the earlier screens collected, minus this one's own fields: they come back as
    visible inputs, and a duplicated name would let the stale hidden value win."""
    own = set(_STEP_FORMS[step].base_fields)
    return [
        (name, value)
        for name, values in answers.lists()
        if name not in _CONTROL_FIELDS and name not in own
        for value in values
    ]


def _next_step(step):
    return _STEPS[_STEPS.index(step) + 1]


def _previous_step(step):
    if step not in _STEPS:
        return _STEPS[0]
    return _STEPS[max(_STEPS.index(step) - 1, 0)]
