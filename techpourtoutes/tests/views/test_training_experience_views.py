import re
from datetime import date

import pytest
from django.contrib.messages import get_messages
from django.core import mail
from django.urls import reverse

from techpourtoutes.models import Beneficiary, Level, TrainingExperience
from techpourtoutes.utils.school_year import (
    current_school_year_end_date,
    current_school_year_start_date,
    next_school_year_start_date,
)


@pytest.mark.django_db
def test_show_user_lists_a_card_per_training_experience(
    client, beneficiary, beneficiary_experience
):
    client.force_login(beneficiary)
    content = client.get(reverse("show_user")).content.decode()
    assert f"training-experience-{beneficiary_experience.pk}" in content
    assert "Spécialité mathématiques" in content


@pytest.mark.django_db
def test_show_user_places_current_year_placeholder_after_future_experience(client, beneficiary):
    next_year = TrainingExperience.objects.create(
        user=beneficiary,
        out_of_scope_school_name="École du bout du monde",
        out_of_scope_formation_name="Licence du bout du monde",
        level=Level.BAC_1,
        start_date=next_school_year_start_date(),
        end_date=date(next_school_year_start_date().year + 1, 8, 31),
    )
    client.force_login(beneficiary)

    content = client.get(reverse("show_user")).content.decode()

    assert content.index(f'id="training-experience-{next_year.pk}"') < content.index(
        'id="training-experience-current-year"'
    )


@pytest.mark.django_db
def test_new_training_experience_get_returns_empty_form(client, beneficiary):
    client.force_login(beneficiary)
    response = client.get(reverse("new_training_experience"))
    assert response.status_code == 200
    assert response.context["form"].initial == {}


@pytest.mark.django_db
def test_create_training_experience_creates_experience(client, beneficiary, school, formation):
    client.force_login(beneficiary)

    response = client.post(
        reverse("create_training_experience"),
        data={
            "period_label": "2024-2025",
            "level": "seconde",
            "formation_id": str(formation.pk),
            "school_id": str(school.pk),
            "school_label": school.location_label,
        },
    )

    assert response.status_code == 200
    assert beneficiary.training_experiences.count() == 1
    created = beneficiary.training_experiences.get()
    assert created.school == school
    assert created.formation == formation


@pytest.mark.django_db
def test_beneficiary_missing_formation_is_saved_reported_and_displayed(
    client, beneficiary, school
):
    client.force_login(beneficiary)

    response = client.post(
        reverse("create_training_experience"),
        data={
            "period_label": "2024-2025",
            "level": "seconde",
            "school_id": str(school.pk),
            "school_label": school.location_label,
            "formation_id": "",
            "formation_label": "Bac pro maréchalerie",
            "formation_not_found": "on",
        },
    )

    assert response.status_code == 200
    created = beneficiary.training_experiences.get()
    assert created.school == school
    assert created.formation is None
    assert created.out_of_scope_formation_name == "Bac pro maréchalerie"

    report = next(msg for msg in mail.outbox if msg.to == ["perfectible@techpourtoutes.io"])
    assert "Bac pro maréchalerie" in report.body
    # The card shows what she typed instead of warning her that something is missing.
    assert "Bac pro maréchalerie" in response.content.decode()
    assert "transmises à l'équipe" not in response.content.decode()


@pytest.mark.django_db
def test_create_training_experience_repositions_card_before_older_experience(
    client, beneficiary, school, formation
):
    older = TrainingExperience.objects.create(
        user=beneficiary,
        school=school,
        formation=formation,
        level=Level.SECONDE,
        start_date=date(2020, 9, 1),
        end_date=date(2021, 8, 31),
    )
    client.force_login(beneficiary)

    response = client.post(
        reverse("create_training_experience"),
        data={
            "period_label": "2022-2023",
            "level": "premiere",
            "formation_id": str(formation.pk),
            "school_id": str(school.pk),
            "school_label": school.location_label,
        },
    )

    assert response.status_code == 200
    content = response.content.decode()
    assert f'hx-swap-oob="beforebegin:#training-experience-{older.pk}"' in content
    created = beneficiary.training_experiences.exclude(pk=older.pk).get()
    # htmx drops the oob-carrying element itself for non-outerHTML swap styles and only
    # inserts its children, so the id must live on a nested element, not the oob element.
    id_tag_start = content.index(f'id="training-experience-{created.pk}"')
    id_tag_open = content.rindex("<", 0, id_tag_start)
    id_tag_close = content.index(">", id_tag_start)
    assert "hx-swap-oob" not in content[id_tag_open:id_tag_close]


@pytest.mark.django_db
def test_create_training_experience_appends_when_it_is_the_earliest(
    client, beneficiary, beneficiary_experience, school, formation
):
    client.force_login(beneficiary)

    response = client.post(
        reverse("create_training_experience"),
        data={
            "period_label": "2020-2021",
            "level": "seconde",
            "formation_id": str(formation.pk),
            "school_id": str(school.pk),
            "school_label": school.location_label,
        },
    )

    assert response.status_code == 200
    assert 'hx-swap-oob="beforeend:#training-experiences"' in response.content.decode()


@pytest.mark.django_db
def test_update_training_experience_repositions_when_period_changes(
    client, beneficiary, beneficiary_experience, school, formation
):
    older = TrainingExperience.objects.create(
        user=beneficiary,
        school=school,
        formation=formation,
        level=Level.SECONDE,
        start_date=date(2020, 9, 1),
        end_date=date(2021, 8, 31),
    )
    client.force_login(beneficiary)

    response = client.post(
        reverse("update_training_experience", args=[beneficiary_experience.pk]),
        data={
            "period_label": "2021-2022",
            "level": "premiere",
            "formation_id": str(formation.pk),
            "school_id": str(school.pk),
            "school_label": school.location_label,
        },
    )

    assert response.status_code == 200
    assert (
        f'hx-swap-oob="beforebegin:#training-experience-{older.pk}"' in response.content.decode()
    )


@pytest.mark.django_db
def test_new_training_experience_is_closed_to_a_pro(client, pro):
    client.force_login(pro)
    response = client.get(reverse("new_training_experience"))
    assert response.status_code == 302
    assert response["Location"] == reverse("show_account")


@pytest.mark.django_db
def test_new_training_experience_is_open_to_a_training_ambassador(client, training_ambassador):
    client.force_login(training_ambassador)
    response = client.get(reverse("new_training_experience"))
    assert response.status_code == 200


@pytest.mark.django_db
def test_show_user_lists_the_training_path_of_a_training_ambassador(
    client, training_ambassador, higher_ed_school
):
    TrainingExperience.objects.create(
        user=training_ambassador,
        school=higher_ed_school,
        out_of_scope_formation_name="Licence",
        start_date=current_school_year_start_date(),
        end_date=current_school_year_end_date(),
    )
    client.force_login(training_ambassador)

    content = client.get(reverse("show_user")).content.decode()

    assert "Licence" in content
    assert "Ajouter une année" in content


@pytest.mark.django_db
def test_show_user_shows_no_training_path_to_a_pro(client, pro, experience):
    client.force_login(pro)

    content = client.get(reverse("show_user")).content.decode()

    assert "Master Informatique" not in content
    assert "Ajouter une année" not in content


@pytest.mark.django_db
def test_edit_training_experience_get_prefills_form(client, beneficiary, beneficiary_experience):
    client.force_login(beneficiary)
    response = client.get(reverse("edit_training_experience", args=[beneficiary_experience.pk]))
    assert response.status_code == 200
    assert response.context["form"].initial["formation_label"] == "Spécialité mathématiques"


@pytest.mark.django_db
def test_edit_training_experience_speaks_to_a_training_ambassador_as_to_the_coalition(
    client, training_ambassador, experience
):
    experience.user = training_ambassador
    experience.save()
    client.force_login(training_ambassador)

    content = client.get(reverse("edit_training_experience", args=[experience.pk])).content
    content = content.decode()

    assert "Votre établissement*" in content
    assert "Voulez-vous vraiment supprimer cette année de formation ?" in content


@pytest.mark.django_db
def test_edit_training_experience_speaks_to_a_beneficiary_as_to_one(
    client, beneficiary, beneficiary_experience
):
    client.force_login(beneficiary)

    content = client.get(reverse("edit_training_experience", args=[beneficiary_experience.pk]))
    content = content.content.decode()

    assert "Ton établissement*" in content
    assert "Veux-tu vraiment supprimer cette année de formation ?" in content


@pytest.mark.django_db
def test_update_training_experience_updates_experience(
    client, beneficiary, beneficiary_experience, higher_ed_school, higher_ed_formation
):
    client.force_login(beneficiary)

    response = client.post(
        reverse("update_training_experience", args=[beneficiary_experience.pk]),
        data={
            "period_label": "2024-2025",
            "level": "bac_1",
            "formation_id": str(higher_ed_formation.pk),
            "school_id": str(higher_ed_school.id),
        },
    )

    assert response.status_code == 200
    beneficiary_experience.refresh_from_db()
    assert beneficiary_experience.formation == higher_ed_formation
    assert beneficiary_experience.school == higher_ed_school


@pytest.mark.django_db
def test_update_training_experience_escapes_the_reflected_level_for_js_context(
    client, beneficiary, beneficiary_experience
):
    # Re-rendered with its errors, the form interpolates the posted level into the Alpine
    # x-data JS string: escapejs emits \u0027 for a quote, where HTML autoescaping would emit
    # &#x27;, which the browser decodes back into a quote closing the string.
    client.force_login(beneficiary)

    response = client.post(
        reverse("update_training_experience", args=[beneficiary_experience.pk]),
        data={"period_label": "2024-2025", "level": "x'X"},
    )

    content = response.content.decode()
    assert "level: 'x\\u0027X'" in content
    assert "level: 'x&#x27;X'" not in content


@pytest.mark.django_db
def test_edit_training_experience_rejects_another_beneficiary(client, beneficiary_experience):

    intruder = Beneficiary(
        username="eve@example.com",
        first_name="Eve",
        last_name="X",
        email="eve@example.com",
        birth_date=date(2007, 1, 1),
    )
    intruder.save()
    client.force_login(intruder)

    response = client.get(reverse("edit_training_experience", args=[beneficiary_experience.pk]))
    assert response.status_code == 404


@pytest.mark.django_db
def test_edit_training_experience_rejects_a_pro(client, beneficiary_experience, pro):
    client.force_login(pro)
    response = client.get(reverse("edit_training_experience", args=[beneficiary_experience.pk]))
    assert response.status_code == 404


@pytest.mark.django_db
def test_destroy_training_experience_removes_experience(
    client, beneficiary, beneficiary_experience
):
    TrainingExperience.objects.create(
        user=beneficiary,
        out_of_scope_school_name="Lycée du bout du monde",
        out_of_scope_formation_name="Terminale générale",
        level=Level.TERMINALE,
        start_date=current_school_year_start_date(),
        end_date=date(current_school_year_start_date().year + 1, 8, 31),
    )
    client.force_login(beneficiary)

    response = client.post(
        reverse("destroy_training_experience", args=[beneficiary_experience.pk])
    )

    assert response.status_code == 200
    assert not beneficiary.training_experiences.filter(pk=beneficiary_experience.pk).exists()


@pytest.mark.django_db
def test_destroy_training_experience_rejects_current_school_year(client, beneficiary):
    current = TrainingExperience.objects.create(
        user=beneficiary,
        out_of_scope_school_name="Lycée du bout du monde",
        out_of_scope_formation_name="Terminale générale",
        level=Level.TERMINALE,
        start_date=current_school_year_start_date(),
        end_date=date(current_school_year_start_date().year + 1, 8, 31),
    )
    client.force_login(beneficiary)

    response = client.post(reverse("destroy_training_experience", args=[current.pk]))

    assert response.status_code == 403
    assert beneficiary.training_experiences.filter(pk=current.pk).exists()


@pytest.mark.django_db
def test_destroy_training_experience_rejects_last_remaining_experience(
    client, beneficiary, beneficiary_experience
):
    client.force_login(beneficiary)

    response = client.post(
        reverse("destroy_training_experience", args=[beneficiary_experience.pk])
    )

    assert response.status_code == 200
    assert response["HX-Redirect"] == reverse("show_account")
    assert beneficiary.training_experiences.filter(pk=beneficiary_experience.pk).exists()
    stored = [str(m) for m in get_messages(response.wsgi_request)]
    assert any("Au moins une formation doit être renseignée." in m for m in stored)


@pytest.mark.django_db
def test_destroy_training_experience_rejects_another_beneficiary(client, beneficiary_experience):

    intruder = Beneficiary(
        username="eve@example.com",
        first_name="Eve",
        last_name="X",
        email="eve@example.com",
        birth_date=date(2007, 1, 1),
    )
    intruder.save()
    client.force_login(intruder)

    response = client.post(
        reverse("destroy_training_experience", args=[beneficiary_experience.pk])
    )

    assert response.status_code == 404
    assert beneficiary_experience.user.training_experiences.filter(
        pk=beneficiary_experience.pk
    ).exists()


@pytest.mark.django_db
def test_destroy_training_experience_rejects_a_pro(client, beneficiary_experience, pro):
    client.force_login(pro)

    response = client.post(
        reverse("destroy_training_experience", args=[beneficiary_experience.pk])
    )

    assert response.status_code == 404
    assert beneficiary_experience.user.training_experiences.filter(
        pk=beneficiary_experience.pk
    ).exists()


@pytest.mark.django_db
def test_edit_training_experience_forms_have_unique_search_result_ids(
    client, beneficiary, beneficiary_experience, school
):
    other = TrainingExperience.objects.create(
        user=beneficiary,
        school=school,
        out_of_scope_formation_name="Seconde générale",
        level=Level.SECONDE,
        start_date=date(2022, 9, 1),
        end_date=date(2023, 8, 31),
    )
    client.force_login(beneficiary)

    first = client.get(
        reverse("edit_training_experience", args=[beneficiary_experience.pk])
    ).content.decode()
    second = client.get(reverse("edit_training_experience", args=[other.pk])).content.decode()

    assert f'id="school-results-{beneficiary_experience.pk}"' in first
    assert f'id="school-results-{other.pk}"' in second
    assert f'id="formation-results-{beneficiary_experience.pk}"' in first
    assert f'id="formation-results-{other.pk}"' in second


@pytest.mark.django_db
def test_show_user_shows_not_enrolled_status_when_no_current_year_experience(client, beneficiary):
    client.force_login(beneficiary)

    content = client.get(reverse("show_user")).content.decode()

    assert "Je ne suis pas inscrite dans une formation" in content
    assert re.search(r'<input[^>]*id="id_not_enrolled"[^>]*>', content) is None


@pytest.mark.django_db
def test_new_training_experience_get_current_year_returns_checked_form(client, beneficiary):
    client.force_login(beneficiary)

    response = client.get(reverse("new_training_experience"), {"current_year": "true"})

    assert response.status_code == 200
    content = response.content.decode()
    checkbox = re.search(r'<input[^>]*id="id_current-year_not_enrolled"[^>]*>', content)
    assert checkbox is not None
    assert "checked" in checkbox.group()


@pytest.mark.django_db
def test_show_user_does_not_duplicate_existing_current_year_experience(client, beneficiary):
    current = TrainingExperience.objects.create(
        user=beneficiary,
        out_of_scope_school_name="Lycée du bout du monde",
        out_of_scope_formation_name="Terminale générale",
        level=Level.TERMINALE,
        start_date=current_school_year_start_date(),
        end_date=date(current_school_year_start_date().year + 1, 8, 31),
    )
    client.force_login(beneficiary)

    content = client.get(reverse("show_user")).content.decode()

    assert content.count(f'id="training-experience-{current.pk}"') == 1
    assert re.search(r'<input[^>]*id="id_not_enrolled"[^>]*>', content) is None


@pytest.mark.django_db
def test_create_training_experience_current_year_not_enrolled_creates_nothing(client, beneficiary):
    client.force_login(beneficiary)

    response = client.post(
        reverse("create_training_experience") + "?current_year=true",
        data={"not_enrolled": "on"},
    )

    assert response.status_code == 200
    assert beneficiary.training_experiences.count() == 0
    content = response.content.decode()
    assert "Je ne suis pas inscrite dans une formation" in content
    assert re.search(r'<input[^>]*id="id_not_enrolled"[^>]*>', content) is None


@pytest.mark.django_db
def test_create_training_experience_current_year_creates_experience(
    client, beneficiary, school, formation
):
    client.force_login(beneficiary)

    response = client.post(
        reverse("create_training_experience") + "?current_year=true",
        data={
            "level": "seconde",
            "formation_id": str(formation.pk),
            "school_id": str(school.pk),
            "school_label": school.location_label,
        },
    )

    assert response.status_code == 200
    assert beneficiary.training_experiences.count() == 1
    created = beneficiary.training_experiences.get()
    assert created.start_date == current_school_year_start_date()
    assert created.school == school


@pytest.mark.django_db
def test_update_training_experience_not_enrolled_deletes_current_year_experience(
    client, beneficiary, beneficiary_experience
):
    current = TrainingExperience.objects.create(
        user=beneficiary,
        out_of_scope_school_name="Lycée du bout du monde",
        out_of_scope_formation_name="Terminale générale",
        level=Level.TERMINALE,
        start_date=current_school_year_start_date(),
        end_date=date(current_school_year_start_date().year + 1, 8, 31),
    )
    client.force_login(beneficiary)

    response = client.post(
        reverse("update_training_experience", args=[current.pk]),
        data={"not_enrolled": "on"},
    )

    assert response.status_code == 200
    assert not beneficiary.training_experiences.filter(pk=current.pk).exists()
    content = response.content.decode()
    assert "Je ne suis pas inscrite dans une formation" in content
    assert re.search(r'<input[^>]*id="id_not_enrolled"[^>]*>', content) is None


@pytest.mark.django_db
def test_edit_training_experience_form_targets_itself_via_htmx(
    client, beneficiary, beneficiary_experience
):
    client.force_login(beneficiary)

    for response in (
        client.get(reverse("new_training_experience")),
        client.get(reverse("new_training_experience"), {"current_year": "true"}),
        client.get(reverse("edit_training_experience", args=[beneficiary_experience.pk])),
    ):
        content = response.content.decode()
        assert content.strip().startswith('<li id="training-experience-')
        assert content.count("<form") == content.count('hx-target="closest li"') == 1


@pytest.mark.django_db
def test_training_experience_card_modifier_targets_closest_ancestor(
    client, beneficiary, beneficiary_experience
):
    client.force_login(beneficiary)

    content = client.get(reverse("show_user")).content.decode()

    assert "hx-target=\"closest [id^='training-experience-']\"" in content
    assert 'hx-target="#training-experience-' not in content


@pytest.mark.django_db
def test_new_training_experience_forms_get_distinct_dom_ids(client, beneficiary):
    client.force_login(beneficiary)

    first = client.get(reverse("new_training_experience"))
    second = client.get(reverse("new_training_experience"))

    first_dom_id = first.context["form"].dom_id
    second_dom_id = second.context["form"].dom_id

    assert first_dom_id != second_dom_id
    assert f'id="training-experience-{first_dom_id}"' in first.content.decode()
    assert f'id="id_{first_dom_id}_level"' in first.content.decode()
    assert f'id="id_{second_dom_id}_level"' in second.content.decode()


@pytest.mark.django_db
def test_training_experience_current_year_and_new_year_forms_do_not_collide(client, beneficiary):
    client.force_login(beneficiary)

    current_year_content = client.get(
        reverse("new_training_experience"), {"current_year": "true"}
    ).content.decode()
    new_year_content = client.get(reverse("new_training_experience")).content.decode()

    assert 'id="id_current-year_level"' in current_year_content
    assert 'id="id_current-year_level"' not in new_year_content


@pytest.mark.django_db
def test_create_training_experience_invalid_rerenders_form_with_consistent_ids(
    client, beneficiary
):
    client.force_login(beneficiary)

    response = client.post(
        reverse("create_training_experience"),
        data={"period_label": "2024-2025"},
    )

    assert response.status_code == 200
    assert response.context["form"].errors
    dom_id = response.context["form"].dom_id
    content = response.content.decode()
    assert f'id="training-experience-{dom_id}"' in content
    assert f'id="id_{dom_id}_level"' in content


@pytest.mark.django_db
def test_create_training_experience_invalid_keeps_current_year_form(client, beneficiary):
    client.force_login(beneficiary)

    response = client.post(
        reverse("create_training_experience") + "?current_year=true",
        data={"not_enrolled": ""},
    )

    assert response.status_code == 200
    form = response.context["form"]
    assert form.errors
    assert form.current_year
    assert form.dom_id == "current-year"
    assert 'id="id_current-year_not_enrolled"' in response.content.decode()


@pytest.mark.django_db
def test_edit_training_experience_forms_get_distinct_dom_ids(
    client, beneficiary, beneficiary_experience, school
):
    other = TrainingExperience.objects.create(
        user=beneficiary,
        school=school,
        out_of_scope_formation_name="Seconde générale",
        level=Level.SECONDE,
        start_date=date(2022, 9, 1),
        end_date=date(2023, 8, 31),
    )
    client.force_login(beneficiary)

    first = client.get(
        reverse("edit_training_experience", args=[beneficiary_experience.pk])
    ).content.decode()
    second = client.get(reverse("edit_training_experience", args=[other.pk])).content.decode()

    assert f'id="id_{beneficiary_experience.pk}_level"' in first
    assert f'id="id_{other.pk}_level"' in second


@pytest.mark.django_db
def test_editing_an_out_of_scope_parcours_reopens_its_free_text_fields(client, beneficiary):
    """Both search components read their own state back, names typed included."""

    experience = TrainingExperience.objects.create(
        user=beneficiary,
        level=Level.BAC_5,
        start_date=current_school_year_start_date(),
        end_date=next_school_year_start_date(),
        out_of_scope_school_name="École du bout du monde",
        out_of_scope_formation_name="Master maréchalerie",
    )
    client.force_login(beneficiary)

    content = client.get(
        reverse("edit_training_experience", args=[experience.pk])
    ).content.decode()

    assert "notFound: 'True' !== ''" in content
    assert "structureName: 'École du bout du monde'" in content
    assert "formationName: 'Master maréchalerie'" in content


@pytest.mark.django_db
def test_a_parcours_without_a_linked_formation_shows_the_name_she_typed(
    client, beneficiary, school
):
    """A formation absent from the catalogue is displayed like any other."""

    TrainingExperience.objects.create(
        user=beneficiary,
        school=school,
        formation=None,
        out_of_scope_formation_name="Spécialité mathématiques",
        level=Level.TERMINALE,
        start_date=date(2023, 9, 1),
        end_date=date(2024, 8, 31),
    )
    client.force_login(beneficiary)

    content = client.get(reverse("show_user")).content.decode()

    assert re.search(
        r"<dt[^>]*>Formation&nbsp;:</dt>\s*<dd[^>]*>Spécialité mathématiques</dd>", content
    )


@pytest.mark.django_db
def test_edit_training_experience_empties_the_searches_of_a_level_her_school_is_not_taught_at(
    client, beneficiary, beneficiary_experience
):
    # Her school and formation are secondary ones: the higher-ed searches, shown once she picks
    # a higher-ed level, start empty instead of offering what would be refused.
    client.force_login(beneficiary)

    response = client.get(reverse("edit_training_experience", args=[beneficiary_experience.pk]))

    content = response.content.decode()
    assert content.count("if ('True' !== 'True')") == 2
    assert content.count("if ('' !== 'True')") == 2


@pytest.mark.django_db
def test_show_user_lists_the_training_experiences_as_one_list(
    client, beneficiary, beneficiary_experience
):
    client.force_login(beneficiary)

    content = client.get(reverse("show_user")).content.decode()

    assert '<ul id="training-experiences"' in content
    assert f'<li id="training-experience-{beneficiary_experience.pk}"' in content
    assert re.search(r"<dt[^>]*>Établissement&nbsp;:</dt>", content)


@pytest.mark.django_db
def test_training_experience_forms_are_grouped_under_their_year(
    client, beneficiary, beneficiary_experience
):
    client.force_login(beneficiary)

    def legend_of(url, **params):
        content = client.get(url, params).content.decode()
        return re.search(r"<fieldset[^>]*>\s*<legend[^>]*>([^<]*)</legend>", content)[1]

    assert (
        legend_of(reverse("edit_training_experience", args=[beneficiary_experience.pk]))
        == "Formation – 2023-2024"
    )
    assert (
        legend_of(reverse("new_training_experience"), current_year="true")
        == "Formation – Année scolaire en cours"
    )
    assert legend_of(reverse("new_training_experience")) == "Formation – nouvelle année"


@pytest.mark.django_db
def test_edit_training_experience_names_what_each_button_clears_or_deletes(
    client, beneficiary, beneficiary_experience
):
    client.force_login(beneficiary)

    content = client.get(
        reverse("edit_training_experience", args=[beneficiary_experience.pk])
    ).content.decode()

    assert 'Effacer l&#x27;établissement <span x-text="query">' in content
    assert 'Effacer la formation <span x-text="query">' in content
    assert 'aria-label="Supprimer la formation – 2023-2024"' in content
