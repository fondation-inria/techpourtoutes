import os

import pytest
from django.core.files.base import ContentFile

from techpourtoutes.models import LegalRepresentativeAuthorization, MakeuseProject, User
from techpourtoutes.tests.birth_dates import birth_date_for_age
from techpourtoutes.tests.models.test_makeuse_project import build_makeuse_project


@pytest.mark.parametrize(
    "civility, age, expected",
    [
        (User.Civility.MADAME, 14, False),
        (User.Civility.MADAME, 15, True),
        (User.Civility.MADAME, 25, True),
        (User.Civility.MADAME, 26, False),
        (User.Civility.MONSIEUR, 20, False),
    ],
)
def test_qualifies_as_beneficiary_a_girl_from_15_to_25(civility, age, expected):
    user = User(civility=civility, birth_date=birth_date_for_age(age))
    assert user.qualifies_as_beneficiary is expected


def test_qualifies_as_beneficiary_nobody_without_a_birth_date():
    assert not User(civility=User.Civility.MADAME).qualifies_as_beneficiary


@pytest.mark.django_db
def test_is_registered_for_mentoring_false_by_default(beneficiary):
    assert beneficiary.is_registered_for_mentoring is False


@pytest.mark.django_db
def test_is_registered_for_mentoring_true_for_an_adult_with_a_jobirl_account(beneficiary):
    beneficiary.jobirl_user_id = 42

    assert beneficiary.is_registered_for_mentoring is True


@pytest.mark.django_db
def test_is_registered_for_mentoring_true_for_a_minor_with_a_legal_representative(
    authorization, beneficiary
):
    assert beneficiary.is_registered_for_mentoring is True


@pytest.mark.django_db
def test_soft_delete_forgets_her_legal_representative_and_the_proof(
    authorization, beneficiary, settings, tmp_path
):
    settings.MEDIA_ROOT = tmp_path
    authorization.proof_pdf.save("proof.pdf", ContentFile(b"%PDF-1.4 proof"))
    stored = authorization.proof_pdf.path

    beneficiary.soft_delete()

    assert not LegalRepresentativeAuthorization.objects.exists()
    assert not os.path.exists(stored)


@pytest.mark.django_db
def test_soft_delete_deletes_the_beneficiarys_makeuse_projects(beneficiary):
    """Her name, parcours and hobbies are on show: leaving the club takes them offline."""
    build_makeuse_project(beneficiary=beneficiary).save()

    beneficiary.soft_delete()

    assert not MakeuseProject.objects.exists()
