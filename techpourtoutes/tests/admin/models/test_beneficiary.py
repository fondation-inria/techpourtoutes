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
def test_admin_beneficiary_deletion_removes_her_account(verified_admin_client, beneficiary):
    url = reverse("admin:techpourtoutes_beneficiary_delete", args=[beneficiary.pk])

    response = verified_admin_client.post(url, {"post": "yes"})

    assert response.status_code == 302
    assert not User.all_objects.filter(pk=beneficiary.pk).exists()


@pytest.mark.django_db
def test_admin_beneficiary_creation_gives_a_passwordless_account_in_madame(
    verified_admin_client,
):
    add_url = reverse("admin:techpourtoutes_beneficiary_add")
    formsets = verified_admin_client.get(add_url).context["inline_admin_formsets"]

    response = verified_admin_client.post(
        add_url,
        {
            **{
                f"{formset.formset.prefix}-{field}": "0"
                for formset in formsets
                for field in ("TOTAL_FORMS", "INITIAL_FORMS")
            },
            "civility": "Monsieur",
            "first_name": "Lina",
            "last_name": "Roux",
            "email": "lina.roux@example.com",
            "birth_date": "2009-05-04",
            "is_active": "on",
        },
    )

    assert response.status_code == 302
    beneficiary = Beneficiary.objects.get(user__email="lina.roux@example.com")
    assert beneficiary.user.civility == User.Civility.MADAME
    assert beneficiary.birth_date.isoformat() == "2009-05-04"
    assert not beneficiary.user.has_usable_password()
