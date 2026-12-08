import pytest

from techpourtoutes.forms import TrainingAmbassadorProgramForm
from techpourtoutes.models import Level

pytestmark = pytest.mark.django_db


def _training(higher_ed_school, higher_ed_formation, **overrides):
    return {
        "level": Level.BAC_3,
        "school_id": str(higher_ed_school.pk),
        "school_label": higher_ed_school.display_label,
        "formation_id": str(higher_ed_formation.pk),
        "formation_label": higher_ed_formation.name,
        **overrides,
    }


def test_program_form_speaks_to_her_as_to_the_coalition():
    form = TrainingAmbassadorProgramForm()

    assert str(form.fields["level"].label) == "Quel est votre niveau d'études actuel ?*"
    assert str(form.fields["school_label"].label) == "Dans quel établissement étudiez-vous ?*"
    assert str(form.fields["formation_label"].label) == "Quelle est votre formation ?*"
    assert str(form.fields["postal_code"].label) == "Quel est votre code postal ?"
    assert str(form.fields["phone"].label) == "Votre numéro de téléphone"


def test_program_form_searches_the_whole_higher_ed_catalogue(
    higher_ed_school, higher_ed_formation
):
    higher_ed_school.training_ambassador_eligible = False
    higher_ed_school.save()

    form = TrainingAmbassadorProgramForm(data=_training(higher_ed_school, higher_ed_formation))

    assert form.is_valid(), form.errors
    assert form.school == higher_ed_school
    assert form.cleaned_data["phone"] == ""


def test_program_form_takes_a_school_missing_from_the_catalogue_with_its_postal_code(
    higher_ed_school, higher_ed_formation
):
    data = _training(
        higher_ed_school,
        higher_ed_formation,
        school_id="",
        school_label="École absente",
        school_not_found="on",
        formation_id="",
        formation_label="Licence cybersécurité",
        formation_not_found="on",
    )

    without_postal_code = TrainingAmbassadorProgramForm(data=data)
    with_postal_code = TrainingAmbassadorProgramForm(data={**data, "postal_code": "75011"})

    assert without_postal_code.errors["postal_code"] == ["Indiquez votre code postal."]
    assert with_postal_code.is_valid(), with_postal_code.errors
    assert with_postal_code.out_of_scope_school_name == "École absente"


def test_program_form_checks_her_phone(higher_ed_school, higher_ed_formation):
    form = TrainingAmbassadorProgramForm(
        data=_training(higher_ed_school, higher_ed_formation, phone="pas un numéro")
    )

    assert "phone" in form.errors
