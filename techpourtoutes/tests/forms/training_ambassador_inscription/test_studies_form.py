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


def test_studies_form_only_searches_the_higher_ed_partner_schools(school, higher_ed_formation):
    school.training_ambassador_eligible = True
    school.save()

    form = TrainingAmbassadorStudiesForm(data=_studies(school, higher_ed_formation))

    assert not form.is_valid()
    assert form.errors["school_id"] == ["Sélectionner un établissement valide."]


def test_studies_form_rejects_a_school_that_is_no_partner(school, formation):
    form = TrainingAmbassadorStudiesForm(
        data=_studies(
            school, formation, school_label=school.location_label, formation_id=str(formation.pk)
        )
    )

    assert not form.is_valid()
    assert form.errors["school_id"] == ["Sélectionner un établissement valide."]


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


def test_studies_form_has_no_way_out_of_the_partner_schools(higher_ed_school, higher_ed_formation):
    form = TrainingAmbassadorStudiesForm(
        data=_studies(
            higher_ed_school,
            higher_ed_formation,
            school_id="",
            school_label="École absente",
            school_not_found="on",
        )
    )

    assert not form.is_valid()
    assert form.errors["school_id"] == ["Sélectionner un établissement valide."]


def test_studies_form_speaks_to_her_as_to_the_coalition():
    form = TrainingAmbassadorStudiesForm()

    assert [str(field.label) for field in form.visible_fields()] == [
        "Quelle est votre date de naissance ?*",
        "Quel est votre niveau d'études actuel ?*",
        "Votre numéro de téléphone",
    ]
    assert str(form.fields["school_label"].label) == "Dans quel établissement étudiez-vous ?*"
    assert str(form.fields["formation_label"].label) == "Quelle est votre formation ?*"


def test_studies_form_may_validate_her_birth_date_alone():
    form = TrainingAmbassadorStudiesForm(data={"birth_date": "2004-05-02"})

    assert form.validate_birth_date_alone() == date(2004, 5, 2)
    assert form.errors == {}


def test_studies_form_validating_her_birth_date_alone_only_reports_it():
    form = TrainingAmbassadorStudiesForm(data={"birth_date": ""})

    assert form.validate_birth_date_alone() is None
    assert list(form.errors) == ["birth_date"]


def test_studies_form_refuses_a_birth_date_to_come():
    tomorrow = (date.today() + timedelta(days=1)).isoformat()
    form = TrainingAmbassadorStudiesForm(data={"birth_date": tomorrow})

    assert form.validate_birth_date_alone() is None
    assert form.errors["birth_date"] == ["La date de naissance ne peut pas être dans le futur."]
