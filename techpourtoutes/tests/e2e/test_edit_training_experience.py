from playwright.sync_api import expect

from .helpers import select_option

# Picking a level of another perimeter only keeps the school and the formation it teaches: what
# that level's search would refuse starts empty, and coming back to her level brings it back.

LEVEL = "Niveau*"


def _edit_her_training(page, live_server, beneficiary, experience):
    page.goto(f"{live_server.url}/se-connecter/token/{beneficiary.issue_login_token()}/")
    page.goto(f"{live_server.url}/mon-compte/profil/")
    page.locator(f"#training-experience-{experience.pk}").get_by_role(
        "button", name="Modifier"
    ).click()


def test_edit_training_experience_empties_a_school_not_taught_at_the_new_level(
    page, live_server, beneficiary, beneficiary_experience, school, formation
):
    _edit_her_training(page, live_server, beneficiary, beneficiary_experience)
    school_id = page.locator('input[name="school_id"]')
    formation_id = page.locator('input[name="formation_id"]')
    expect(school_id).to_have_value(str(school.pk))

    select_option(page, LEVEL, "Bac +1")
    expect(school_id).to_have_value("")
    expect(formation_id).to_have_value("")

    select_option(page, LEVEL, "Terminale")
    expect(school_id).to_have_value(str(school.pk))
    expect(formation_id).to_have_value(str(formation.pk))


def test_edit_training_experience_keeps_a_school_taught_at_both_levels(
    page, live_server, beneficiary, beneficiary_experience, school
):
    school.higher_ed = True
    school.save()
    _edit_her_training(page, live_server, beneficiary, beneficiary_experience)

    select_option(page, LEVEL, "Bac +1")
    expect(page.locator('input[name="school_id"]')).to_have_value(str(school.pk))
    expect(page.locator('input[name="formation_id"]')).to_have_value("")
