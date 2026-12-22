from django.conf import settings
from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from ..forms import ManifesteSignatureForm
from ..tasks import upsert_manifeste_signatory_task
from ..utils.training_ambassador_refusal import refusal_reason

MANIFESTE_TEMPLATE = "coalition/new_manifeste_signature.html"


def coalition_home(request):
    return render(request, "coalition/coalition_home.html", {})


def new_mentor(request):
    return render(request, "coalition/new_mentor.html", {})


def new_work_ambassador(request):
    return render(request, "coalition/new_work_ambassador.html", {})


def new_training_ambassador(request):
    return render(
        request,
        "coalition/new_training_ambassador.html",
        {
            "cta_href": _training_ambassador_cta_href(request.user),
            "refusal_reason": _training_ambassador_refusal_reason(request.user),
        },
    )


# A visitor signs up through her own funnel, a beneficiary of a partner school from her account;
# anybody else sees the button disabled, with the reason.
def _training_ambassador_cta_href(user):
    if not user.is_authenticated:
        return reverse("new_training_ambassador_inscription_funnel")
    if not refusal_reason(user):
        return reverse("new_training_ambassador_role")
    return None


def _training_ambassador_refusal_reason(user):
    return refusal_reason(user) if user.is_authenticated else ""


def new_structure_engagement(request):
    return render(request, "coalition/new_structure_engagement.html", {})


def new_internship(request):
    return render(request, "coalition/new_internship.html", {})


def new_workshop_request(request):
    return render(request, "coalition/new_workshop_request.html", {})


def new_manifeste_signature(request):
    return _render_manifeste_signature_form(request)


@require_POST
def create_manifeste_signature(request):
    form = ManifesteSignatureForm(data=request.POST)
    if not form.is_valid():
        messages.error(
            request,
            "Des erreurs empêchent la validation du formulaire, "
            "merci de les corriger et de réessayer à nouveau.",
        )
        return _render_manifeste_signature_form(request, data=request.POST)

    form.save()
    request.session["manifeste_newsletter_consent"] = form.cleaned_data["newsletter_consent"]
    if settings.BREVO_SYNC_ENABLED and form.cleaned_data["newsletter_consent"]:
        upsert_manifeste_signatory_task.delay(
            first_name=form.cleaned_data["first_name"],
            last_name=form.cleaned_data["last_name"],
            email=form.cleaned_data["email"],
            structure_name=form.cleaned_data["structure_name"],
        )
    return redirect("show_manifeste_signature")


def _render_manifeste_signature_form(request, data=None):
    """The page holds the form twice, for small and large screens: each needs ids of its own for
    its labels to name its fields."""
    return render(
        request,
        MANIFESTE_TEMPLATE,
        {
            "form": ManifesteSignatureForm(data=data),
            "mobile_form": ManifesteSignatureForm(data=data, auto_id="mobile_%s"),
        },
    )


def show_manifeste_signature(request):
    manifeste_url = f"{settings.SITE_URL}/notre-manifeste/"
    return render(
        request,
        "coalition/show_manifeste_signature.html",
        {
            "linkedin_share_url": f"https://www.linkedin.com/sharing/share-offsite/?url={manifeste_url}",
            "newsletter_consent": request.session.get("manifeste_newsletter_consent", False),
        },
    )
