from datetime import date
from urllib.parse import urlencode, urlparse

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.paginator import Paginator
from django.db.models import Exists, OuterRef, Value
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from ..decorators import beneficiary_required
from ..forms import (
    BeneficiaryHigherEducationTrainingExperienceForm,
    BeneficiaryHighSchoolTrainingExperienceForm,
    BeneficiaryLastDiplomaTrainingExperienceForm,
    StudyStatus,
    UpcomingFeatureNotificationForm,
)
from ..models import (
    ClickedJobPosting,
    Event,
    EventRegistration,
    JobPosting,
    MakeuseProject,
    SavedEvent,
    SavedJobPosting,
)
from ..tasks import create_upcoming_feature_notification_task
from ..utils.dates import compute_age
from ..utils.territories import DEPARTMENT_CODES, REGIONS
from ..utils.urls import safe_url

EVENTS_PER_PAGE = 18
MAKEUSE_PROJECTS_PER_PAGE = 6
JOB_POSTINGS_PER_PAGE = 20
SEARCH_MIN_LENGTH = 2
BENEFICIARY_JOB_POSTINGS_PER_PAGE = 5
# The pupils' tabs with no partner yet: left empty, they offer to be told when offers come.
NOTIFIED_CATEGORIES = [
    JobPosting.Category.SECONDE_INTERNSHIP,
    JobPosting.Category.TROISIEME_INTERNSHIP,
]

# ------------------- pages -------------------


def program_home(request):
    return render(request, "program/program_home.html", {})


def new_upcoming_feature_notification(request):
    return _render_upcoming_feature_notification_form(request, UpcomingFeatureNotificationForm())


@require_POST
def create_upcoming_feature_notification(request):
    form = UpcomingFeatureNotificationForm(data=request.POST)
    if not form.is_valid():
        messages.error(
            request,
            "Des erreurs empêchent la validation du formulaire, "
            "merci de les corriger et de réessayer à nouveau.",
        )
        return _render_upcoming_feature_notification_form(request, form)

    if settings.BREVO_SYNC_ENABLED:
        create_upcoming_feature_notification_task.delay(
            email=form.cleaned_data["email"], list_id=settings.BREVO_EMAIL_NOTIFICATION_LIST_ID
        )
    messages.success(
        request,
        "Merci, nous te préviendrons dès que cette fonctionnalité sera disponible.",
    )
    return redirect("new_upcoming_feature_notification")


def new_mentoree(request):
    beneficiary = _beneficiary(request)
    cta_href = reverse("mentoring_funnel")
    cta_label = "S'inscrire au mentorat"
    cta_disabled = False
    if not request.user.is_authenticated:
        cta_href = f"{reverse('new_beneficiary_inscription_funnel')}?wants_mentor=1"
    if beneficiary is not None:
        if beneficiary.jobirl_user_id:
            cta_href = reverse("login_to_jobirl")
            cta_label = "Rejoindre mon espace mentorat"
        elif beneficiary.is_registered_for_mentoring:
            cta_href = ""
            cta_label = "Rejoindre mon espace mentorat"
            cta_disabled = True
    return render(
        request,
        "program/new_mentoree.html",
        {"cta_href": cta_href, "cta_label": cta_label, "cta_disabled": cta_disabled},
    )


def new_training_ambassador_beneficiary(request):
    beneficiary = _beneficiary(request)
    cta_href = None
    cta_label = "Rejoindre le club"
    if not request.user.is_authenticated:
        cta_href = f"{reverse('new_beneficiary_inscription_funnel')}?wants_training_ambassador=1"
    if beneficiary is not None:
        cta_href = reverse("new_training_ambassador_request")
        cta_label = "Échanger avec une étudiante"
        if beneficiary.has_requested_training_ambassador:
            cta_href = reverse("show_account")
            cta_label = "Voir mon compte"
    return render(
        request,
        "program/new_training_ambassador_beneficiary.html",
        {"cta_href": cta_href, "cta_label": cta_label},
    )


def index_makeuses(request):
    beneficiary = _beneficiary(request)
    cta_href = None
    if not request.user.is_authenticated:
        cta_href = f"{reverse('new_beneficiary_inscription_funnel')}?submits_makeuse_project=1"
    if beneficiary is not None:
        cta_href = reverse("new_makeuse_project_submission")
    return render(
        request,
        "program/index_makeuses.html",
        {
            "cta_href": cta_href,
            "makeuse_projects": Paginator(
                MakeuseProject.objects.select_related("beneficiary").order_by("-created_at"),
                MAKEUSE_PROJECTS_PER_PAGE,
            ).get_page(request.GET.get("page")),
        },
    )


def show_makeuse_project(request, slug):
    return render(
        request,
        "program/show_makeuse_project.html",
        {
            "project": get_object_or_404(MakeuseProject, slug=slug),
            "back_url": _back_to_listing(request, "index_makeuses", anchor="projets"),
        },
    )


@never_cache
def index_events(request):
    return render(
        request,
        "program/index_events.html",
        _events_context(request, page=request.GET.get("page")),
    )


@never_cache
def show_event(request, slug):
    beneficiary = _beneficiary(request)
    event = get_object_or_404(Event.objects.visible_to(request.user), slug=slug)
    back_url = _back_to_listing(
        request,
        "index_events",
        "index_beneficiary_events",
        "index_pro_events",
        anchor=f"evenement-{event.slug}",
    )
    return render(
        request,
        "program/show_event.html",
        {
            "event": event,
            "saved": _is_saved(beneficiary, event),
            "bookmark_action": _bookmark_action(request.user, beneficiary),
            "back_url": back_url,
            "page_url": _with_way_back(request.path, back_url),
            "is_organizer": event.is_organized_by(request.user),
            "is_open_to_visitor": event.is_open_to(request.user),
            "registered": request.user.is_authenticated
            and event.registrations.filter(user=request.user).exists(),
        },
    )


@require_POST
@login_required
def update_saved_event(request, pk):
    beneficiary = _beneficiary_or_404(request)
    event = get_object_or_404(Event.objects.approved(), pk=pk)
    label = request.POST.get("label") == "true"
    saved = SavedEvent.objects.toggle(event=event, beneficiary=beneficiary)
    messages.success(request, "Événement enregistré" if saved else "Événement retiré")
    return render(
        request,
        "program/partials/update_saved_event.html",
        {
            "event": event,
            "saved": saved,
            "bookmark_action": "toggle",
            "label": label,
            "rosette": request.POST.get("rosette") == "true",
            "oob": True,
        },
    )


def create_saved_event_modal(request, pk):
    event = get_object_or_404(Event.objects.approved(), pk=pk)
    return render(
        request,
        "program/partials/create_saved_event_modal.html",
        {"event": event, "way_back": _way_back(request, reverse("show_event", args=[event.slug]))},
    )


def create_event_registration_modal(request, pk):
    event = get_object_or_404(
        Event.objects.approved().filter(audience=Event.Audience.TARGETED), pk=pk
    )
    return render(
        request, "program/partials/create_event_registration_modal.html", {"event": event}
    )


@require_POST
@login_required
def create_event_registration(request, pk):
    event = get_object_or_404(Event.objects.approved(), pk=pk)
    if not event.takes_registrations:
        raise Http404
    if not event.is_open_to(request.user):
        raise PermissionDenied
    EventRegistration.objects.get_or_create(event=event, user=request.user)
    return render(
        request,
        "program/partials/create_event_registration.html",
        {"event": event, "registered": True, "is_open_to_visitor": True},
    )


@require_POST
@login_required
def destroy_event_registration(request, pk):
    event = get_object_or_404(Event.objects.approved(), pk=pk)
    event.registrations.filter(user=request.user).delete()
    return render(
        request,
        "program/partials/destroy_event_registration.html",
        {
            "event": event,
            "registered": False,
            "is_open_to_visitor": event.is_open_to(request.user),
        },
    )


def show_participation_modal(request, pk):
    beneficiary = _beneficiary(request)
    event = get_object_or_404(Event.objects.approved(), pk=pk)
    return render(
        request,
        "program/partials/show_participation_modal.html",
        {
            "event": event,
            "beneficiary": beneficiary,
            "is_candidacy": event.access_type == Event.AccessType.CANDIDACY,
            "saved": _is_saved(beneficiary, event),
            "bookmark_action": _bookmark_action(request.user, beneficiary),
        },
    )


def _render_upcoming_feature_notification_form(request, form):
    return render(request, "program/new_upcoming_feature_notification.html", {"form": form})


@never_cache
def index_job_postings(request):
    return _render_job_postings(request, UpcomingFeatureNotificationForm())


@require_POST
def create_job_posting_notification(request):
    category = _job_posting_category(request)
    if category not in NOTIFIED_CATEGORIES:
        raise Http404
    form = UpcomingFeatureNotificationForm(data=request.POST)
    if not form.is_valid():
        messages.error(
            request,
            "Des erreurs empêchent la validation du formulaire, "
            "merci de les corriger et de réessayer à nouveau.",
        )
        return _render_job_postings(request, form)

    if settings.BREVO_SYNC_ENABLED:
        create_upcoming_feature_notification_task.delay(
            email=form.cleaned_data["email"], list_id=_internship_notification_list_id(category)
        )
    messages.success(
        request, "Merci, nous te préviendrons dès que les offres de stage seront disponibles."
    )
    return redirect(f"{reverse('index_job_postings')}?category={category}")


def _job_posting_category(request):
    category = request.GET.get("category")
    if category not in JobPosting.Category.values:
        return JobPosting.Category.HIGHER_ED_INTERNSHIP
    return category


def _internship_notification_list_id(category):
    return {
        JobPosting.Category.SECONDE_INTERNSHIP: (
            settings.BREVO_SECONDE_INTERNSHIP_NOTIFICATION_LIST_ID
        ),
        JobPosting.Category.TROISIEME_INTERNSHIP: (
            settings.BREVO_TROISIEME_INTERNSHIP_NOTIFICATION_LIST_ID
        ),
    }[category]


def _render_job_postings(request, notification_form):
    beneficiary = _beneficiary(request)
    category = _job_posting_category(request)
    domains = JobPosting.domains_for(category)
    ticked_domains = _ticked(request, "domain", domains)
    ticked_departments = _ticked(request, "department", DEPARTMENT_CODES)
    contract_types = JobPosting.CATEGORY_CONTRACT_TYPES.get(category, [])
    ticked_contract_types = _ticked(request, "contract_type", contract_types)
    # A CDI lasts as long as it lasts: ticked alone, it leaves no duration to choose from.
    only_cdi = ticked_contract_types == [JobPosting.ContractType.CDI]
    durations = [] if category in JobPosting.PUPIL_CATEGORIES else list(JobPosting.Duration)
    ticked_durations = [] if only_cdi else _ticked(request, "duration", durations)
    search = request.GET.get("q", "").strip()
    searching = len(search) >= SEARCH_MIN_LENGTH
    sort_by_date = request.GET.get("sort") == "date"
    query = request.GET.copy()
    query.pop("page", None)
    return render(
        request,
        "program/index_job_postings.html",
        {
            "category": category,
            "form": notification_form,
            "query": query.urlencode(),
            "search": search,
            "searching": searching,
            "notified_tab_unfiltered": category in NOTIFIED_CATEGORIES
            and not (searching or ticked_domains or ticked_departments),
            "sort_by_date": sort_by_date,
            "search_errors": [f"Saisis au moins {SEARCH_MIN_LENGTH} caractères"]
            if search and not searching
            else [],
            "domains": [(domain, domain.label) for domain in domains],
            "ticked_domains": ticked_domains,
            "regions": REGIONS,
            "ticked_departments": ticked_departments,
            "contract_types": [
                (contract_type, contract_type.label) for contract_type in contract_types
            ],
            "ticked_contract_types": ticked_contract_types,
            "durations": [(duration, duration.label) for duration in durations],
            "ticked_durations": ticked_durations,
            "only_cdi": only_cdi,
            "bookmark_action": _bookmark_action(request.user, beneficiary),
            "job_postings": Paginator(
                _searched_and_sorted(
                    _with_saved_flag(JobPosting.objects.filter(category=category), beneficiary)
                    .in_domains(ticked_domains)
                    .in_departments(ticked_departments)
                    .with_contract_types(ticked_contract_types)
                    .with_durations(ticked_durations),
                    search if searching else None,
                    sort_by_date,
                ),
                JOB_POSTINGS_PER_PAGE,
            ).get_page(request.GET.get("page")),
        },
    )


@never_cache
def show_job_posting(request, pk):
    beneficiary = _beneficiary(request)
    job_posting = get_object_or_404(JobPosting.objects.with_last_updated_at(), pk=pk)
    back_url = _back_to_listing(
        request,
        "index_job_postings",
        "index_beneficiary_job_postings",
        anchor=f"{_job_posting_anchor_prefix(request)}-{job_posting.pk}",
    )
    return render(
        request,
        "program/show_job_posting.html",
        {
            "job_posting": job_posting,
            "saved": _is_job_posting_saved(beneficiary, job_posting),
            "bookmark_action": _bookmark_action(request.user, beneficiary),
            "back_url": back_url,
            "page_url": _with_way_back(request.path, back_url),
            "show_welcome_modal": request.session.pop("show_welcome_modal", False),
        },
    )


def show_job_posting_application_modal(request, pk):
    beneficiary = _beneficiary(request)
    job_posting = get_object_or_404(JobPosting, pk=pk)
    return render(
        request,
        "program/partials/show_job_posting_application_modal.html",
        {
            "job_posting": job_posting,
            "saved": _is_job_posting_saved(beneficiary, job_posting),
            "bookmark_action": _bookmark_action(request.user, beneficiary),
            "page_url": safe_url(request, request.GET.get("back", "")),
        },
    )


@require_POST
@login_required
def update_saved_job_posting(request, pk):
    beneficiary = _beneficiary_or_404(request)
    job_posting = get_object_or_404(JobPosting, pk=pk)
    saved = SavedJobPosting.objects.toggle(job_posting=job_posting, beneficiary=beneficiary)
    messages.success(request, "Offre enregistrée" if saved else "Offre retirée")
    return render(
        request,
        "program/partials/update_saved_job_posting.html",
        {
            "job_posting": job_posting,
            "saved": saved,
            "bookmark_action": "toggle",
            "card": request.POST.get("card") == "true",
            "oob": True,
        },
    )


def create_saved_job_posting_modal(request, pk):
    job_posting = get_object_or_404(JobPosting, pk=pk)
    return render(
        request,
        "program/partials/create_saved_job_posting_modal.html",
        {
            "job_posting": job_posting,
            "way_back": _on_its_card(
                _way_back(request, reverse("show_job_posting", args=[job_posting.pk])), job_posting
            ),
        },
    )


@require_POST
@login_required
def create_clicked_job_posting(request, pk):
    beneficiary = _beneficiary_or_404(request)
    job_posting = get_object_or_404(JobPosting, pk=pk)
    ClickedJobPosting.objects.get_or_create(job_posting=job_posting, beneficiary=beneficiary)
    return HttpResponse(status=204)


@require_POST
@login_required
def update_clicked_job_posting(request, pk):
    beneficiary = _beneficiary_or_404(request)
    job_posting = get_object_or_404(JobPosting, pk=pk)
    clicked = ClickedJobPosting.objects.toggle(job_posting=job_posting, beneficiary=beneficiary)
    messages.success(
        request, "Candidature remise dans ton suivi" if clicked else "Candidature retirée"
    )
    return render(
        request,
        "program/partials/update_clicked_job_posting.html",
        {"job_posting": job_posting, "clicked": clicked, "oob": True},
    )


@beneficiary_required
def destroy_clicked_job_posting_modal(request, pk):
    return render(
        request,
        "program/partials/destroy_clicked_job_posting_modal.html",
        {"job_posting": get_object_or_404(JobPosting, pk=pk)},
    )


@require_POST
@login_required
def destroy_clicked_job_posting(request, pk):
    """Taking a posting out of her follow-up can keep it among her saved ones."""
    beneficiary = _beneficiary_or_404(request)
    job_posting = get_object_or_404(JobPosting, pk=pk)
    ClickedJobPosting.objects.filter(job_posting=job_posting, beneficiary=beneficiary).delete()
    saved = request.POST.get("save") == "true"
    if saved:
        SavedJobPosting.objects.get_or_create(job_posting=job_posting, beneficiary=beneficiary)
    _remember_if_she_skips_the_removal_modal(
        request, beneficiary, "skip_clicked_job_posting_removal_modal"
    )
    return redirect(
        _back_to_listing(
            request,
            "index_beneficiary_job_postings",
            anchor="opportunites-enregistrees" if saved else "candidatures-entamees",
        )
    )


@beneficiary_required
def destroy_saved_job_posting_modal(request, pk):
    return render(
        request,
        "program/partials/destroy_saved_job_posting_modal.html",
        {"job_posting": get_object_or_404(JobPosting, pk=pk)},
    )


@require_POST
@login_required
def destroy_saved_job_posting(request, pk):
    beneficiary = _beneficiary_or_404(request)
    job_posting = get_object_or_404(JobPosting, pk=pk)
    SavedJobPosting.objects.filter(job_posting=job_posting, beneficiary=beneficiary).delete()
    _remember_if_she_skips_the_removal_modal(
        request, beneficiary, "skip_saved_job_posting_removal_modal"
    )
    return redirect(
        _back_to_listing(
            request, "index_beneficiary_job_postings", anchor="opportunites-enregistrees"
        )
    )


def _removal_action(skips_modal):
    return "toggle" if skips_modal else "confirm_removal"


def _remember_if_she_skips_the_removal_modal(request, beneficiary, field):
    if request.POST.get("skip_modal") == "true":
        setattr(beneficiary, field, True)
        beneficiary.save(update_fields=[field])


def _ticked(request, name, allowed):
    return [value for value in request.GET.getlist(name) if value in allowed]


def _with_saved_flag(job_postings, beneficiary):
    """Only one query: each posting carries whether the visitor already saved it."""
    if beneficiary is None:
        return job_postings.annotate(saved=Value(False))
    return job_postings.annotate(
        saved=Exists(
            SavedJobPosting.objects.filter(job_posting=OuterRef("pk"), beneficiary=beneficiary)
        )
    )


def _searched_and_sorted(job_postings, search, sort_by_date):
    if not search:
        return job_postings.latest_first()
    found = job_postings.search(search)
    return found.latest_first() if sort_by_date else found.most_relevant_first()


@beneficiary_required
@never_cache
def index_beneficiary_job_postings(request):
    beneficiary = request.user
    return render(
        request,
        "program/index_beneficiary_job_postings.html",
        {
            "bookmark_action": _removal_action(beneficiary.skip_saved_job_posting_removal_modal),
            "follow_up_action": _removal_action(
                beneficiary.skip_clicked_job_posting_removal_modal
            ),
            "clicked_job_postings": Paginator(
                JobPosting.objects.filter(clicked_by=beneficiary).latest_first(),
                BENEFICIARY_JOB_POSTINGS_PER_PAGE,
            ).get_page(request.GET.get("clicked_job_postings_page")),
            "saved_job_postings": Paginator(
                JobPosting.objects.filter(saved_by=beneficiary)
                .annotate(saved=Value(True))
                .latest_first(),
                BENEFICIARY_JOB_POSTINGS_PER_PAGE,
            ).get_page(request.GET.get("saved_job_postings_page")),
        },
    )


# ------------------- events -------------------


def save_pending_event(request, event_pk):
    """Save the bookmark that sent the user to the login or the signup screen once logged in."""
    beneficiary = _beneficiary(request)
    if beneficiary is None or not event_pk:
        return False
    try:
        event = Event.objects.approved().get(pk=event_pk)
    except Event.DoesNotExist, ValidationError:
        return False
    SavedEvent.objects.get_or_create(event=event, beneficiary=beneficiary)
    messages.success(request, "Événement enregistré")
    return True


def register_pending_event(request, event_pk):
    """Register her, once logged in, for the event that sent her to the login or the signup
    screen. Returns the event, or None when she may not take part in it."""
    try:
        event = Event.objects.approved().get(pk=event_pk)
    except Event.DoesNotExist, ValidationError:
        return None
    if not (event.takes_registrations and event.is_open_to(request.user)):
        return None
    EventRegistration.objects.get_or_create(event=event, user=request.user)
    return event


def register_pending_event_on_sign_up(request, event_pk):
    """A new account lands on its welcome modal, which then says she is registered too."""
    event = register_pending_event(request, event_pk)
    if event is not None:
        request.session["registered_event_title"] = event.title


def save_pending_job_posting(request, job_posting_pk):
    """Save the job posting that sent the user to the login or the signup screen once logged
    in. Returns the posting to land her back on, or None."""
    beneficiary = _beneficiary(request)
    if beneficiary is None or not job_posting_pk:
        return None
    try:
        job_posting = JobPosting.objects.get(pk=job_posting_pk)
    except JobPosting.DoesNotExist, ValidationError:
        return None
    SavedJobPosting.objects.get_or_create(job_posting=job_posting, beneficiary=beneficiary)
    messages.success(request, "Offre enregistrée")
    return job_posting


def _events_context(request, page):
    beneficiary = _beneficiary(request)
    ticked_departments = _ticked(request, "department", DEPARTMENT_CODES)
    ticked_event_types = _ticked(request, "subcategory", Event.Subcategory.values)
    ticked_location_types = _ticked(request, "location_type", Event.LocationType.values)
    date_from = _date_param(request, "date_from")
    date_to = _date_param(request, "date_to")
    free_only = request.GET.get("free") == "1"
    upcoming = (
        Event.objects.approved()
        .upcoming()
        .with_location_types(ticked_location_types)
        .in_departments(ticked_departments)
        .in_subcategories(ticked_event_types)
        .overlapping(date_from, date_to)
    )
    if free_only:
        upcoming = upcoming.free()
    search = request.GET.get("q", "").strip()
    searching = len(search) >= SEARCH_MIN_LENGTH
    sort_by_date = request.GET.get("sort") == "date"
    query = request.GET.copy()
    query.pop("page", None)
    return {
        "events": _events_page(
            beneficiary,
            _searched_events(upcoming, search if searching else None, sort_by_date),
            page,
        ),
        "bookmark_action": _bookmark_action(request.user, beneficiary),
        "query": query.urlencode(),
        "filtering": bool(
            ticked_departments
            or ticked_event_types
            or date_from
            or date_to
            or free_only
            or ticked_location_types
            or searching
        ),
        "regions": REGIONS,
        "ticked_departments": ticked_departments,
        "event_types": Event.Subcategory.sorted_choices(),
        "ticked_event_types": ticked_event_types,
        "location_types": [
            (Event.LocationType.ONLINE, "En ligne uniquement"),
            (Event.LocationType.PHYSICAL, "En présentiel uniquement"),
        ],
        "ticked_location_types": ticked_location_types,
        "date_from": date_from,
        "date_to": date_to,
        "free_only": free_only,
        "search": search,
        "searching": searching,
        "sort_by_date": sort_by_date,
        "search_errors": [f"Saisis au moins {SEARCH_MIN_LENGTH} caractères"]
        if search and not searching
        else [],
    }


def _searched_events(events, search, sort_by_date):
    """By date, they stay in their own order: the nearest first."""
    if not search:
        return events
    found = events.search(search)
    return found if sort_by_date else found.most_relevant_first()


def _date_param(request, name):
    try:
        return date.fromisoformat(request.GET.get(name, ""))
    except ValueError:
        return None


def _events_page(beneficiary, upcoming, page):
    """Only one query: each event carries whether the visitor already bookmarked it."""
    if beneficiary is None:
        upcoming = upcoming.annotate(saved=Value(False))
    else:
        upcoming = upcoming.annotate(
            saved=Exists(SavedEvent.objects.filter(event=OuterRef("pk"), beneficiary=beneficiary))
        )
    return Paginator(upcoming, EVENTS_PER_PAGE).get_page(page)


def _job_posting_anchor_prefix(request):
    anchor_prefix = request.GET.get("ancre")
    return anchor_prefix if anchor_prefix in ("candidature", "enregistree") else "offre"


def _back_to_listing(request, *listings, anchor=""):
    """The first listing is the fallback. `anchor` only follows a visitor who came from the
    listing: she goes back to where she was, whereas one who landed here from elsewhere starts
    at the top of the listing."""
    for candidate in (request.GET.get("back", ""), request.headers.get("referer", "")):
        back_url = _authorized_back_url(request, candidate, listings)
        if back_url:
            return f"{back_url}#{anchor}" if anchor else back_url
    return reverse(listings[0])


def _authorized_back_url(request, url, listings):
    """Only a same-origin link to one of the listings is trusted as a back link —
    anything else (an external host, an unrelated page) is ignored."""
    parsed = urlparse(url)
    if (
        not url
        or parsed.netloc not in ("", request.get_host())
        or parsed.path not in (reverse(name) for name in listings)
    ):
        return None
    return parsed.path + (f"?{parsed.query}" if parsed.query else "")


def _with_way_back(url, back_url):
    """The page with its own way back, so that coming back to it later keeps the listing."""
    return f"{url}?{urlencode({'back': back_url})}"


def _way_back(request, fallback):
    """Where closing the sign-up or login funnel a modal leads to brings her back: the page the
    modal was told, else the one htmx says it was opened from — a listing keeps its filters."""
    opened_from = urlparse(safe_url(request, request.headers.get("HX-Current-URL", "")))
    return (
        safe_url(request, request.GET.get("back", ""))
        or opened_from._replace(scheme="", netloc="").geturl()
        or fallback
    )


def _on_its_card(way_back, job_posting):
    """Back on the listing, she lands on the card she bookmarked rather than at the top."""
    parsed = urlparse(way_back)
    if parsed.path != reverse("index_job_postings"):
        return way_back
    return parsed._replace(fragment=f"offre-{job_posting.pk}").geturl()


def _bookmark_action(user, beneficiary):
    """Only a beneficiary can save an event or an offer; a signed-in pro is not invited to try."""
    if beneficiary is not None:
        return "toggle"
    return "" if user.is_authenticated else "signup"


def _is_saved(beneficiary, event):
    return (
        beneficiary is not None
        and SavedEvent.objects.filter(event=event, beneficiary=beneficiary).exists()
    )


def _is_job_posting_saved(beneficiary, job_posting):
    return (
        beneficiary is not None
        and SavedJobPosting.objects.filter(
            job_posting=job_posting, beneficiary=beneficiary
        ).exists()
    )


def _beneficiary(request):
    return request.user if request.user.is_authenticated and request.user.is_beneficiary else None


def _beneficiary_or_404(request):
    beneficiary = _beneficiary(request)
    if beneficiary is None:
        raise Http404
    return beneficiary


# ------------------- steps shared by both funnels -------------------

# The inscription funnel (views/beneficiary/inscription_views.py) and the mentoring one
# (views/beneficiary/mentoring_views.py) ask the same three questions and render the same field
# partials (partials/fields/*.html); what feeds them lives here. Only where an answer
# comes from — the browser's sessionStorage or the account — stays funnel-specific.

TRAINING_EXPERIENCE_FORMS = {
    StudyStatus.HIGH_SCHOOL: BeneficiaryHighSchoolTrainingExperienceForm,
    StudyStatus.HIGHER_EDUCATION: BeneficiaryHigherEducationTrainingExperienceForm,
    StudyStatus.FINISHED: BeneficiaryLastDiplomaTrainingExperienceForm,
    StudyStatus.RESUMING: BeneficiaryLastDiplomaTrainingExperienceForm,
}


def training_experience_context(study_status, form=None, initial=None):
    return {
        "study_status": study_status,
        "form": form or TRAINING_EXPERIENCE_FORMS[study_status](initial=initial),
    }


def is_minor(birth_date):
    return birth_date is not None and compute_age(birth_date) < 18


def require_legal_representative(form, minor):
    if not (form.is_valid() and minor):
        return
    for field in ("legal_representative_name", "legal_representative_email"):
        if not form.cleaned_data[field]:
            form.add_error(field, "Ce champ est obligatoire.")
