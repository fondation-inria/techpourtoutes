from datetime import date, timedelta

import pytest

from techpourtoutes.forms import TrainingAmbassadorMissingInformationForm
from techpourtoutes.models import Level, TrainingExperience, User
from techpourtoutes.tests.birth_dates import birth_date_for_age

pytestmark = pytest.mark.django_db


def _save(user, **data):
    form = TrainingAmbassadorMissingInformationForm(data=data)
    assert form.is_valid(), form.errors
    form.save(user)
    return User.objects.get(pk=user.pk)


def test_training_ambassador_missing_information_form_requires_the_birth_date():
    form = TrainingAmbassadorMissingInformationForm(data={"level": Level.BAC_3})
    assert "birth_date" in form.errors


def test_training_ambassador_missing_information_form_refuses_a_birth_date_to_come():
    tomorrow = (date.today() + timedelta(days=1)).isoformat()

    form = TrainingAmbassadorMissingInformationForm(
        data={"birth_date": tomorrow, "level": Level.BAC_3}
    )

    assert form.errors["birth_date"] == ["La date de naissance ne peut pas être dans le futur."]


def test_training_ambassador_missing_information_form_requires_the_level():
    form = TrainingAmbassadorMissingInformationForm(data={"birth_date": "2004-05-02"})
    assert "level" in form.errors


def test_training_ambassador_missing_information_form_saves_her_birth_date(training_ambassador):
    saved = _save(training_ambassador, birth_date="1990-05-02", level=Level.BAC_3)
    assert saved.birth_date == date(1990, 5, 2)


def test_training_ambassador_missing_information_form_completes_the_level_of_her_last_training(
    training_ambassador, higher_ed_school
):
    older = TrainingExperience.objects.create(
        user=training_ambassador,
        school=higher_ed_school,
        out_of_scope_formation_name="Licence",
        start_date=date(2023, 9, 1),
        end_date=date(2024, 8, 31),
    )
    last = TrainingExperience.objects.create(
        user=training_ambassador,
        school=higher_ed_school,
        out_of_scope_formation_name="Master",
        start_date=date(2025, 9, 1),
        end_date=date(2026, 8, 31),
    )

    _save(training_ambassador, birth_date="2004-05-02", level=Level.BAC_4)

    older.refresh_from_db()
    last.refresh_from_db()
    assert (older.level, last.level) == ("", Level.BAC_4)


def test_training_ambassador_missing_information_form_makes_a_girl_under_26_a_beneficiary_too(
    training_ambassador,
):
    saved = _save(
        training_ambassador, birth_date=birth_date_for_age(22).isoformat(), level=Level.BAC_3
    )
    assert saved.is_beneficiary
    assert saved.is_training_ambassador


def test_training_ambassador_missing_information_form_leaves_a_26_year_old_an_ambassador_only(
    training_ambassador,
):
    saved = _save(
        training_ambassador, birth_date=birth_date_for_age(26).isoformat(), level=Level.BAC_3
    )
    assert not saved.is_beneficiary
