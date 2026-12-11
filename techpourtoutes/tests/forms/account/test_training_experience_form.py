from datetime import date

import pytest

from techpourtoutes.forms import TrainingExperienceForm
from techpourtoutes.models import Formation, Level, TrainingExperience
from techpourtoutes.utils.school_year import (
    current_school_year_label,
    current_school_year_start_date,
)


@pytest.mark.django_db
def test_form_prefills_from_experience_with_school(beneficiary_experience, school, formation):
    form = TrainingExperienceForm(experience=beneficiary_experience)
    assert form.initial["level"] == "terminale"
    assert form.initial["period_label"] == "2023-2024"
    assert form.initial["formation_id"] == str(formation.pk)
    assert form.initial["formation_label"] == "Spécialité mathématiques"
    assert form.initial["school_id"] == str(school.pk)
    # A secondary school is offered with its postal code, and comes back the same way.
    assert form.initial["school_label"] == school.location_label


@pytest.mark.django_db
def test_form_prefills_from_experience_with_higher_ed_school(
    beneficiary, higher_ed_school, higher_ed_formation
):
    experience = TrainingExperience.objects.create(
        user=beneficiary,
        school=higher_ed_school,
        formation=higher_ed_formation,
        level=Level.BAC_1,
        start_date=date(2023, 9, 1),
        end_date=date(2024, 8, 31),
    )

    form = TrainingExperienceForm(experience=experience)
    assert form.initial["school_id"] == str(higher_ed_school.id)
    assert form.initial["school_label"] == higher_ed_school.display_label


@pytest.mark.django_db
def test_form_locks_period_label_for_current_school_year_experience(
    beneficiary, school, formation
):
    current = TrainingExperience.objects.create(
        user=beneficiary,
        school=school,
        formation=formation,
        level=Level.TERMINALE,
        start_date=current_school_year_start_date(),
        end_date=date(current_school_year_start_date().year + 1, 8, 31),
    )

    form = TrainingExperienceForm(experience=current)
    assert form.fields["period_label"].disabled

    form = TrainingExperienceForm(
        experience=current,
        data={
            "period_label": "2000-2001",
            "level": "terminale",
            "formation_id": str(formation.pk),
            "school_id": str(school.pk),
            "school_label": school.location_label,
        },
    )
    assert form.is_valid(), form.errors
    saved = form.save(current)

    assert saved.start_date == current_school_year_start_date()


@pytest.mark.django_db
def test_form_rejects_duplicate_period_label_for_same_beneficiary(beneficiary, school, formation):
    TrainingExperience.objects.create(
        user=beneficiary,
        school=school,
        formation=formation,
        level=Level.TERMINALE,
        start_date=date(2024, 9, 1),
        end_date=date(2025, 8, 31),
    )

    form = TrainingExperienceForm(
        user=beneficiary,
        data={
            "period_label": "2024-2025",
            "level": "premiere",
            "formation_id": str(formation.pk),
            "school_id": str(school.pk),
            "school_label": school.location_label,
        },
    )

    assert not form.is_valid()
    assert form.errors["period_label"] == ["Tu as déjà renseigné cette année."]


@pytest.mark.django_db
def test_form_tells_a_training_ambassador_of_a_duplicate_period_as_to_the_coalition(
    training_ambassador, higher_ed_school
):
    TrainingExperience.objects.create(
        user=training_ambassador,
        school=higher_ed_school,
        out_of_scope_formation_name="Licence informatique",
        level=Level.BAC_1,
        start_date=date(2024, 9, 1),
        end_date=date(2025, 8, 31),
    )

    form = TrainingExperienceForm(user=training_ambassador, data={"period_label": "2024-2025"})

    assert not form.is_valid()
    assert form.errors["period_label"] == ["Vous avez déjà renseigné cette année."]


@pytest.mark.django_db
def test_form_allows_keeping_own_period_label_when_editing(beneficiary, school, formation):
    experience = TrainingExperience.objects.create(
        user=beneficiary,
        school=school,
        formation=formation,
        level=Level.TERMINALE,
        start_date=date(2024, 9, 1),
        end_date=date(2025, 8, 31),
    )

    form = TrainingExperienceForm(
        experience=experience,
        data={
            "period_label": "2024-2025",
            "level": "terminale",
            "formation_id": str(formation.pk),
            "school_id": str(school.pk),
            "school_label": school.location_label,
        },
    )

    assert form.is_valid(), form.errors


@pytest.mark.django_db
def test_form_valid_when_not_enrolled_for_current_year_without_level_formation_or_school(
    beneficiary,
):
    form = TrainingExperienceForm(
        user=beneficiary,
        current_year=True,
        data={"not_enrolled": "on"},
    )
    assert form.is_valid(), form.errors
    assert form.cleaned_data["not_enrolled"] is True


@pytest.mark.django_db
def test_form_still_requires_a_level_when_not_not_enrolled():
    """Without a level there is no perimeter, so neither school nor formation resolves."""

    form = TrainingExperienceForm(data={"period_label": "2024-2025"})

    assert not form.is_valid()
    assert "level" in form.errors


@pytest.mark.django_db
def test_form_requires_a_formation_once_the_school_is_known(school, formation):
    form = TrainingExperienceForm(
        data={
            "period_label": "2024-2025",
            "level": "terminale",
            "school_id": str(school.pk),
            "school_label": school.location_label,
        }
    )

    assert not form.is_valid()
    assert "formation_id" in form.errors


@pytest.mark.django_db
def test_form_rejects_a_formation_the_school_does_not_teach(school, formation):
    elsewhere = Formation(onisep_id="9999", name="Diplôme d'ingénieur")
    elsewhere.save()

    form = TrainingExperienceForm(
        data={
            "period_label": "2024-2025",
            "level": "terminale",
            "school_id": str(school.pk),
            "school_label": school.location_label,
            "formation_id": str(elsewhere.pk),
        }
    )

    assert not form.is_valid()
    assert "formation_id" in form.errors


@pytest.mark.django_db
def test_form_reports_the_school_before_the_formation(school, formation):
    form = TrainingExperienceForm(
        data={
            "period_label": "2024-2025",
            "level": "terminale",
            "school_id": "not-a-real-identifier",
            "formation_id": str(formation.pk),
        }
    )

    assert "school_id" in form.errors
    assert "formation_id" not in form.errors


@pytest.mark.django_db
def test_a_missing_formation_keeps_the_school_and_saves_nothing_else(beneficiary, school):
    form = TrainingExperienceForm(
        data={
            "period_label": "2024-2025",
            "level": "terminale",
            "school_id": str(school.pk),
            "school_label": school.location_label,
            "formation_id": "",
            "formation_label": "Bac pro maréchalerie",
            "formation_not_found": "on",
        },
        user=beneficiary,
    )
    assert form.is_valid(), form.errors

    experience = form.save(TrainingExperience(user=beneficiary))

    assert experience.school == school
    assert experience.formation is None
    assert form.has_missing_record


@pytest.mark.django_db
def test_form_prefills_an_out_of_scope_experience_with_its_typed_names(beneficiary):
    experience = TrainingExperience.objects.create(
        user=beneficiary,
        level=Level.TERMINALE,
        start_date=date(2024, 9, 1),
        end_date=date(2025, 8, 31),
        out_of_scope_school_name="Lycée du bout du monde",
        out_of_scope_formation_name="Bac pro maréchalerie",
    )

    form = TrainingExperienceForm(experience=experience)

    assert form.initial["school_label"] == "Lycée du bout du monde"
    assert form.initial["school_not_found"] is True
    assert form.initial["formation_label"] == "Bac pro maréchalerie"
    assert form.initial["formation_not_found"] is True


@pytest.mark.django_db
def test_finding_the_school_again_erases_its_typed_name(beneficiary, school, formation):
    experience = TrainingExperience.objects.create(
        user=beneficiary,
        level=Level.TERMINALE,
        start_date=date(2024, 9, 1),
        end_date=date(2025, 8, 31),
        out_of_scope_school_name="Lycée du bout du monde",
        out_of_scope_formation_name="Bac pro maréchalerie",
    )

    form = TrainingExperienceForm(
        experience=experience,
        data={
            "period_label": "2024-2025",
            "level": "terminale",
            "school_id": str(school.pk),
            "school_label": school.location_label,
            "formation_id": str(formation.pk),
            "formation_label": formation.name,
        },
    )
    assert form.is_valid(), form.errors

    saved = form.save(experience)

    assert saved.school == school
    assert saved.out_of_scope_school_name == ""
    assert saved.formation == formation
    assert saved.out_of_scope_formation_name == ""


@pytest.mark.django_db
def test_form_has_no_not_enrolled_field_when_not_current_year(beneficiary):
    form = TrainingExperienceForm(user=beneficiary)

    assert "not_enrolled" not in form.fields


@pytest.mark.django_db
def test_form_period_label_choices_exclude_current_school_year_when_not_current_year(
    beneficiary,
):
    form = TrainingExperienceForm(user=beneficiary)

    values = [value for value, _ in form.fields["period_label"].choices]
    assert current_school_year_label() not in values


@pytest.mark.django_db
def test_form_for_current_year_without_experience_locks_period_label_and_defaults_checked(
    beneficiary,
):
    form = TrainingExperienceForm(user=beneficiary, current_year=True)

    assert form.fields["period_label"].disabled
    assert form.initial["period_label"] == current_school_year_label()
    assert form.fields["not_enrolled"].initial is True


@pytest.mark.django_db
def test_form_for_current_year_creates_experience_when_not_enrolled_is_unchecked(
    beneficiary, school, formation
):
    form = TrainingExperienceForm(
        user=beneficiary,
        current_year=True,
        data={
            "level": "seconde",
            "formation_id": str(formation.pk),
            "school_id": str(school.pk),
            "school_label": school.location_label,
        },
    )
    assert form.is_valid(), form.errors

    experience = form.save(TrainingExperience(user=beneficiary))
    experience.refresh_from_db()
    assert experience.start_date == current_school_year_start_date()
    assert experience.school == school


@pytest.mark.django_db
def test_form_rejects_secondary_level_without_school():
    form = TrainingExperienceForm(data={"period_label": "2024-2025", "level": "terminale"})
    assert not form.is_valid()
    assert "school_id" in form.errors


@pytest.mark.django_db
def test_form_rejects_bac_plus_level_without_higher_ed_school():
    form = TrainingExperienceForm(data={"period_label": "2024-2025", "level": "bac_1"})
    assert not form.is_valid()
    assert "school_id" in form.errors


@pytest.mark.django_db
def test_form_rejects_unknown_school_identifier():
    form = TrainingExperienceForm(
        data={
            "period_label": "2024-2025",
            "level": "terminale",
            "school_id": "not-a-real-identifier",
        }
    )
    assert not form.is_valid()
    assert "school_id" in form.errors
