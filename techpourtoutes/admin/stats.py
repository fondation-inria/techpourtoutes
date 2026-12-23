from datetime import timedelta

from django.db.models import Exists, OuterRef
from django.utils import timezone

from techpourtoutes.models import (
    Beneficiary,
    Formation,
    ManifesteSignature,
    Pro,
    School,
    TrainingAmbassador,
    User,
)

STATS_PERIOD_DAYS = 30


def users_stats():
    since = timezone.now() - timedelta(days=STATS_PERIOD_DAYS)
    return {
        "total": _stat("Utilisateurs enregistrés", User.objects.all(), since),
        "breakdown": [
            _stat("Bénéficiaires", Beneficiary.objects.all(), since),
            _stat("Pros", Pro.objects.all(), since),
            _stat("Ambassadrices étudiantes", TrainingAmbassador.objects.all(), since),
        ],
    }


def pro_stats():
    since = timezone.now() - timedelta(days=STATS_PERIOD_DAYS)
    return {
        "total": _stat("Pros", Pro.objects.all(), since),
        "breakdown": [
            _stat(
                "Mentors", Pro.objects.filter(engagements__contains=[Pro.Engagement.MENTOR]), since
            ),
            _stat(
                "Proposition de mécénat",
                Pro.objects.filter(engagements__contains=[Pro.Engagement.SPONSOR]),
                since,
            ),
            _stat(
                "Ambassadrices métier",
                Pro.objects.filter(engagements__contains=[Pro.Engagement.WORK_AMBASSADOR]),
                since,
            ),
            _stat(
                "Demandes d'atelier",
                Pro.objects.filter(engagements__contains=[Pro.Engagement.WORKSHOPS]),
                since,
            ),
        ],
    }


def manifeste_stats():
    """Signing up is signing the manifeste too: an address found on both sides counts once in the
    total, where it first signed."""
    since = timezone.now() - timedelta(days=STATS_PERIOD_DAYS)
    signatures = ManifesteSignature.objects.all()
    adherents = User.objects.filter(manifesto_signed_at__isnull=False)
    on_the_page = _stat("", signatures.exclude(_already(adherents)), since)
    by_signing_up = _stat("", adherents.exclude(_already(signatures)), since)
    return {
        "total": {
            "label": "Nombre de signatures totales du manifeste",
            "total": on_the_page["total"] + by_signing_up["total"],
            "recent": on_the_page["recent"] + by_signing_up["recent"],
        },
        "breakdown": [
            _stat("Signatures via la page manifeste", signatures, since),
            _stat("Signataires engagées ensuite", adherents.filter(_already(signatures)), since),
        ],
    }


def school_stats():
    return {"total": _count("Établissements", School.objects.all())}


def formation_stats():
    return {"total": _count("Formations", Formation.objects.all())}


def _already(queryset):
    """Whether the same address is in `queryset`, from an earlier date."""
    return Exists(queryset.filter(email=OuterRef("email"), created_at__lt=OuterRef("created_at")))


def _stat(label, queryset, since):
    return {
        **_count(label, queryset),
        "recent": queryset.filter(created_at__gte=since).count(),
    }


def _count(label, queryset):
    """A stat without the 30-day delta, which says nothing of data landing through an import."""
    return {"label": label, "total": queryset.count()}
