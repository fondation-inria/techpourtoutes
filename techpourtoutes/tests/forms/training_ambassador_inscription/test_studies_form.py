from datetime import date, timedelta

import pytest

from techpourtoutes.forms import TrainingAmbassadorStudiesForm
from techpourtoutes.models import Level, TrainingExperience
from techpourtoutes.utils.school_year import (
    current_school_year_end_date,
    current_school_year_start_date,
)

pytestmark = pytest.mark.django_db


def _studies(higher_ed_school, higher_ed_formation, **overrides):
    return {
        "birth_date": "2004-05-02",
        "level": Level.BAC_3,
        "school_id": str(higher_ed_school.pk),
        "school_label": higher_ed_school.display_label,
        "formation_id": str(higher_ed_formation.pk),
        "formation_label": higher_ed_formation.name,
        **overrides,
    }


def test_studies_form_save_creates_her_training_of_the_current_school_year(
    training_ambassador, higher_ed_school, higher_ed_formation
):
    form = TrainingAmbassadorStudiesForm(data=_studies(higher_ed_school, higher_ed_formation))
    assert form.is_valid(), form.errors

    experience = form.save(training_ambassador)

    assert experience.user == training_ambassador
    assert experience.school == higher_ed_school
    assert experience.formation == higher_ed_formation
    assert experience.level == Level.BAC_3
    assert experience.start_date == current_school_year_start_date()
    assert experience.end_date == current_school_year_end_date()


def test_studies_form_reads_her_birth_date_and_leaves_the_phone_optional(
    higher_ed_school, higher_ed_formation
):
    form = TrainingAmbassadorStudiesForm(data=_studies(higher_ed_school, higher_ed_formation))

    assert form.is_valid(), form.errors
    assert form.cleaned_data["birth_date"] == date(2004, 5, 2)
    assert form.cleaned_data["phone"] == ""


def test_studies_form_requires_her_birth_date(higher_ed_school, higher_ed_formation):
    form = TrainingAmbassadorStudiesForm(
        data=_studies(higher_ed_school, higher_ed_formation, birth_date="")
    )

    assert not form.is_valid()
    assert "birth_date" in form.errors


def test_studies_form_only_offers_the_higher_ed_levels(school, formation):
    form = TrainingAmbassadorStudiesForm(data=_studies(school, formation, level=Level.TERMINALE))

    assert [value for value, _ in form.fields["level"].choices if value] == [
        level.value for level in TrainingExperience.HIGHER_ED_LEVELS
    ]
    assert not form.is_valid()
    assert "level" in form.errors


def test_studies_form_searches_the_whole_higher_ed_catalogue(
    higher_ed_school, higher_ed_formation
):
    higher_ed_school.training_ambassador_eligible = False
    higher_ed_school.save()

    form = TrainingAmbassadorStudiesForm(data=_studies(higher_ed_school, higher_ed_formation))

    assert form.is_valid(), form.errors
    assert form.school == higher_ed_school


def test_studies_form_refuses_a_school_of_secondary_education(school, higher_ed_formation):
    form = TrainingAmbassadorStudiesForm(data=_studies(school, higher_ed_formation))

    assert not form.is_valid()
    assert form.errors["school_id"] == ["Sélectionner un établissement valide."]


def _school_not_found(higher_ed_school, higher_ed_formation, **overrides):
    return _studies(
        higher_ed_school,
        higher_ed_formation,
        school_id="",
        school_label="École absente",
        school_not_found="on",
        **overrides,
    )


def test_studies_form_takes_a_school_missing_from_the_catalogue_with_its_postal_code(
    higher_ed_school, higher_ed_formation
):
    data = _school_not_found(higher_ed_school, higher_ed_formation)

    without_postal_code = TrainingAmbassadorStudiesForm(data=data)
    with_postal_code = TrainingAmbassadorStudiesForm(data={**data, "postal_code": "75011"})

    assert without_postal_code.errors["postal_code"] == ["Indiquez votre code postal."]
    assert with_postal_code.is_valid(), with_postal_code.errors
    assert with_postal_code.out_of_scope_school_name == "École absente"
    assert with_postal_code.out_of_scope_postal_code == "75011"


def _validated(data):
    form = TrainingAmbassadorStudiesForm(data=data)
    assert form.is_valid(), form.errors
    return form


def test_studies_form_tells_whether_her_school_is_a_partner(higher_ed_school, higher_ed_formation):
    partner = _validated(_studies(higher_ed_school, higher_ed_formation))
    not_found = _validated(
        _school_not_found(higher_ed_school, higher_ed_formation, postal_code="75011")
    )
    higher_ed_school.training_ambassador_eligible = False
    higher_ed_school.save()
    no_partner = _validated(_studies(higher_ed_school, higher_ed_formation))

    assert partner.at_a_partner_school
    assert not not_found.at_a_partner_school
    assert not no_partner.at_a_partner_school


def test_studies_form_accepts_a_formation_missing_from_the_catalogue_once_named(
    higher_ed_school, higher_ed_formation
):
    unnamed = TrainingAmbassadorStudiesForm(
        data=_studies(
            higher_ed_school,
            higher_ed_formation,
            formation_id="",
            formation_label="",
            formation_not_found="on",
        )
    )
    named = TrainingAmbassadorStudiesForm(
        data=_studies(
            higher_ed_school,
            higher_ed_formation,
            formation_id="",
            formation_label="Licence cybersécurité",
            formation_not_found="on",
        )
    )

    assert unnamed.errors["formation_label"] == ["Le nom de la formation est obligatoire."]
    assert named.is_valid(), named.errors
    assert named.out_of_scope_formation_name == "Licence cybersécurité"


def test_studies_form_speaks_to_her_as_to_the_coalition():
    form = TrainingAmbassadorStudiesForm()

    assert {name: str(field.label) for name, field in form.fields.items() if field.label} == {
        "birth_date": "Quelle est votre date de naissance ?*",
        "level": "Quel est votre niveau d'études actuel ?*",
        "school_label": "Dans quel établissement étudiez-vous ?*",
        "formation_label": "Quelle est votre formation ?*",
        "postal_code": "Quel est votre code postal ?",
        "phone": "Votre numéro de téléphone",
    }


def test_studies_form_refuses_a_birth_date_to_come(higher_ed_school, higher_ed_formation):
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    form = TrainingAmbassadorStudiesForm(
        data=_studies(higher_ed_school, higher_ed_formation, birth_date=tomorrow)
    )

    assert form.errors["birth_date"] == ["La date de naissance ne peut pas être dans le futur."]


def test_studies_form_checks_her_phone(higher_ed_school, higher_ed_formation):
    form = TrainingAmbassadorStudiesForm(
        data=_studies(higher_ed_school, higher_ed_formation, phone="pas un numéro")
    )

    assert "phone" in form.errors
