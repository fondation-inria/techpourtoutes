import pytest
from django.urls import reverse

from techpourtoutes.models import (
    Beneficiary,
    ClickedJobPosting,
    SavedEvent,
    SavedJobPosting,
    User,
)


@pytest.mark.django_db
def test_beneficiary_page_lists_training_experiences(
    verified_admin_client, beneficiary, beneficiary_experience
):
    url = reverse("admin:techpourtoutes_beneficiary_change", args=[beneficiary.pk])
    content = verified_admin_client.get(url).content.decode()
    assert "Spécialité mathématiques" in content
    assert "Lycée Voltaire" in content


@pytest.mark.django_db
def test_beneficiary_page_lists_the_events_she_saved(verified_admin_client, beneficiary, event):
    SavedEvent.objects.toggle(event=event, beneficiary=beneficiary)

    url = reverse("admin:techpourtoutes_beneficiary_change", args=[beneficiary.pk])
    content = verified_admin_client.get(url).content.decode()

    assert "Salon des métiers du numérique" in content
    assert "Événements sauvegardés" in content


@pytest.mark.django_db
def test_beneficiary_page_lists_the_job_postings_she_saved(
    verified_admin_client, beneficiary, job_posting
):
    SavedJobPosting.objects.toggle(job_posting=job_posting, beneficiary=beneficiary)

    url = reverse("admin:techpourtoutes_beneficiary_change", args=[beneficiary.pk])
    content = verified_admin_client.get(url).content.decode()

    assert "Développeuse web" in content
    assert "Offres d&#x27;emploi sauvegardées" in content


@pytest.mark.django_db
def test_beneficiary_page_lists_the_job_postings_she_clicked(
    verified_admin_client, beneficiary, job_posting
):
    ClickedJobPosting(job_posting=job_posting, beneficiary=beneficiary).save()

    url = reverse("admin:techpourtoutes_beneficiary_change", args=[beneficiary.pk])
    content = verified_admin_client.get(url).content.decode()

    assert "Développeuse web" in content
    assert "Offres d&#x27;emploi cliquées" in content


@pytest.mark.django_db
def test_beneficiary_page_shows_her_legal_representative_authorization(
    verified_admin_client, beneficiary, authorization
):
    url = reverse("admin:techpourtoutes_beneficiary_change", args=[beneficiary.pk])
    content = verified_admin_client.get(url).content.decode()

    assert "Autorisation de la personne responsable légale" in content
    assert "marie.petit@example.com" in content
    assert "en attente" in content


@pytest.mark.django_db
def test_adding_a_beneficiary_creates_a_passwordless_madame(verified_admin_client):
    response = verified_admin_client.post(
        reverse("admin:techpourtoutes_beneficiary_add"),
        {
            "first_name": "Léa",
            "last_name": "Petit",
            "email": "lea@example.com",
            "is_active": "on",
            **{
                f"{prefix}-{count}": "0"
                for prefix in (
                    "training_experiences",
                    "event_saves",
                    "job_posting_saves",
                    "job_posting_clicks",
                    "legal_representative_authorization",
                )
                for count in ("TOTAL_FORMS", "INITIAL_FORMS")
            },
        },
    )

    assert response.status_code == 302
    beneficiary = Beneficiary.objects.get(email="lea@example.com")
    assert not beneficiary.has_usable_password()
    assert beneficiary.civility == User.Civility.MADAME


@pytest.mark.django_db
def test_deleting_a_beneficiary_deletes_her_account(verified_admin_client, beneficiary):
    url = reverse("admin:techpourtoutes_beneficiary_delete", args=[beneficiary.pk])

    verified_admin_client.post(url, {"post": "yes"})

    assert not User.all_objects.filter(pk=beneficiary.pk).exists()


@pytest.mark.django_db
def test_beneficiary_page_warns_that_deactivating_her_removes_her_from_discord(
    verified_admin_client, beneficiary
):
    beneficiary.discord_user_id = 1234
    beneficiary.save()
    url = reverse("admin:techpourtoutes_beneficiary_change", args=[beneficiary.pk])

    content = verified_admin_client.get(url).content.decode()

    assert "retiré du serveur Discord" in content
