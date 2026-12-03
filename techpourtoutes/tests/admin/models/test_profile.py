import re
from datetime import date

import pytest
from django.urls import reverse

from techpourtoutes.models import Level, TrainingExperience

pytestmark = pytest.mark.django_db


def _beneficiary_page(client, beneficiary):
    url = reverse("admin:techpourtoutes_beneficiary_change", args=[beneficiary.pk])
    return client.get(url).content.decode()


def test_her_parcours_comes_after_her_fields_and_before_the_other_inlines(
    verified_admin_client, beneficiary, beneficiary_experience
):
    content = _beneficiary_page(verified_admin_client, beneficiary)

    assert (
        content.index('name="is_active"')
        < content.index("Formations suivies")
        < content.index("Événements sauvegardés")
    )


def test_her_parcours_links_the_school_and_formation_of_the_catalogue(
    verified_admin_client, beneficiary, beneficiary_experience
):
    content = _beneficiary_page(verified_admin_client, beneficiary)

    school_url = reverse(
        "admin:techpourtoutes_school_change", args=[beneficiary_experience.school.pk]
    )
    formation_url = reverse(
        "admin:techpourtoutes_formation_change", args=[beneficiary_experience.formation.pk]
    )
    assert f'href="{school_url}"' in content
    assert f'href="{formation_url}"' in content


def test_her_parcours_shows_what_she_typed_without_a_link(verified_admin_client, beneficiary):
    TrainingExperience.objects.create(
        user=beneficiary.user,
        out_of_scope_school_name="Lycée des Rêveries",
        out_of_scope_formation_name="Bac pro Imaginaire",
        level=Level.TERMINALE,
        start_date=date(2023, 9, 1),
        end_date=date(2024, 8, 31),
    )

    content = _beneficiary_page(verified_admin_client, beneficiary)

    assert "Lycée des Rêveries" in content
    assert "Bac pro Imaginaire" in content
    assert not re.search(r"/(school|formation)/[0-9a-f-]{36}/change/", content)
