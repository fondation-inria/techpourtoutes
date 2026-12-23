import re
from datetime import date

from playwright.sync_api import expect

from techpourtoutes.models import TrainingExperience
from techpourtoutes.models.level import Level

from .helpers import select_option

# The structure name only means something once she works in a structure: like the inscription
# funnel, the account form hides it as soon as she says she is retired or jobless.

STRUCTURE_TYPE = "Type de structure*"


def test_edit_user_hides_the_structure_name_of_a_pro_without_a_structure(page, live_server, pro):
    pro.structure_type = "company"
    pro.save()
    page.goto(f"{live_server.url}/se-connecter/token/{pro.issue_login_token()}/")
    page.goto(f"{live_server.url}/mon-compte/profil/")
    page.get_by_role("button", name="Modifier").first.click()
    structure_name = page.locator('input[name="structure_name"]')
    expect(structure_name).to_be_visible()

    select_option(page, STRUCTURE_TYPE, "Je suis à la retraite")
    expect(structure_name).to_be_hidden()

    select_option(page, STRUCTURE_TYPE, "Entreprise")
    expect(structure_name).to_be_visible()


def test_edit_user_empties_the_school_search_of_another_structure_type(page, live_server, pro):
    pro.structure_type = "school"
    pro.structure_name = "Lycée Voltaire"
    pro.save()
    page.goto(f"{live_server.url}/se-connecter/token/{pro.issue_login_token()}/")
    page.goto(f"{live_server.url}/mon-compte/profil/")
    page.get_by_role("button", name="Modifier").first.click()
    saved_school = page.get_by_role("button", name="Effacer l'établissement Lycée Voltaire")
    expect(saved_school).to_be_visible()

    select_option(page, STRUCTURE_TYPE, "Établissement du supérieur")
    expect(saved_school).to_have_count(0)
    expect(page.get_by_role("combobox", name="Établissement*")).to_have_value("")
    expect(page.locator('input[name="structure_name"]')).to_have_value("")

    select_option(page, STRUCTURE_TYPE, "Collège ou lycée")
    expect(saved_school).to_be_visible()


def test_edit_user_empties_the_structure_name_of_another_structure_type(page, live_server, pro):
    pro.structure_type = "company"
    pro.structure_name = "Inria"
    pro.save()
    page.goto(f"{live_server.url}/se-connecter/token/{pro.issue_login_token()}/")
    page.goto(f"{live_server.url}/mon-compte/profil/")
    page.get_by_role("button", name="Modifier").first.click()
    structure_name = page.locator('input[name="structure_name"]')
    expect(structure_name).to_have_value("Inria")

    select_option(page, STRUCTURE_TYPE, "Association")
    expect(structure_name).to_have_value("")

    select_option(page, STRUCTURE_TYPE, "Entreprise")
    expect(structure_name).to_have_value("Inria")


# Each section of the profile swaps for its form and back: the focus goes to the form, then back
# to the button that opened it, or a screen reader is left at the top of the page.

EDIT_USER_INFO = "Modifier les informations personnelles"


def _edit_user_info(page, live_server, pro):
    page.goto(f"{live_server.url}/se-connecter/token/{pro.issue_login_token()}/")
    page.goto(f"{live_server.url}/mon-compte/profil/")
    page.get_by_role("button", name=EDIT_USER_INFO).click()


def test_edit_user_focuses_the_title_of_the_form(page, live_server, pro):
    _edit_user_info(page, live_server, pro)

    expect(page.get_by_role("heading", name="Informations personnelles")).to_be_focused()


def test_show_user_info_gives_the_focus_back_to_the_edit_button(page, live_server, pro):
    _edit_user_info(page, live_server, pro)

    page.get_by_role("button", name="Annuler").click()
    expect(page.get_by_role("button", name=EDIT_USER_INFO)).to_be_focused()


def test_show_user_focuses_nothing_on_load(page, live_server, pro):
    page.goto(f"{live_server.url}/se-connecter/token/{pro.issue_login_token()}/")
    page.goto(f"{live_server.url}/mon-compte/profil/")

    assert page.evaluate("document.activeElement === document.body")


def _open_profile_of(page, live_server, beneficiary):
    page.goto(f"{live_server.url}/se-connecter/token/{beneficiary.issue_login_token()}/")
    page.goto(f"{live_server.url}/mon-compte/profil/")


def test_edit_training_experience_focuses_the_delete_button_of_a_past_one(
    page, live_server, beneficiary, beneficiary_experience
):
    _open_profile_of(page, live_server, beneficiary)

    page.get_by_role("button", name="Modifier la formation – 2023-2024").click()
    expect(page.get_by_role("button", name="Supprimer la formation – 2023-2024")).to_be_focused()


def test_edit_training_experience_focuses_the_enrolment_of_the_current_one(
    page, live_server, beneficiary
):
    _open_profile_of(page, live_server, beneficiary)

    page.get_by_role("button", name="Modifier la formation – Année scolaire en cours").click()
    expect(page.locator("#training-experiences form input[type=checkbox]")).to_be_focused()


def test_new_training_experience_focuses_its_year(page, live_server, beneficiary):
    _open_profile_of(page, live_server, beneficiary)

    page.get_by_role("button", name="Ajouter une année").click()
    expect(page.locator("#training-experiences form button[aria-expanded]").first).to_be_focused()


def test_new_training_experience_cancelled_focuses_the_add_button(page, live_server, beneficiary):
    _open_profile_of(page, live_server, beneficiary)
    page.get_by_role("button", name="Ajouter une année").click()

    page.get_by_role("button", name="Annuler").click()
    expect(page.get_by_role("button", name="Ajouter une année")).to_be_focused()


def test_destroy_training_experience_focuses_the_add_button(
    page, live_server, beneficiary, beneficiary_experience, school, formation
):
    TrainingExperience.objects.create(
        user=beneficiary,
        school=school,
        formation=formation,
        level=Level.PREMIERE,
        start_date=date(2022, 9, 1),
        end_date=date(2023, 8, 31),
    )
    _open_profile_of(page, live_server, beneficiary)
    page.get_by_role("button", name="Modifier la formation – 2023-2024").click()
    page.once("dialog", lambda dialog: dialog.accept())

    page.get_by_role("button", name="Supprimer la formation – 2023-2024").click()
    expect(page.get_by_role("button", name="Modifier la formation – 2023-2024")).to_have_count(0)
    expect(page.get_by_role("button", name="Ajouter une année")).to_be_focused()


def test_edit_user_email_focuses_the_email_field(page, live_server, beneficiary):
    _open_profile_of(page, live_server, beneficiary)

    page.get_by_role("button", name="Changer mon adresse mail").click()
    expect(page.locator("#account-email-section input[name=email]")).to_be_focused()


def test_update_user_focuses_the_first_invalid_field(page, live_server, pro):
    _edit_user_info(page, live_server, pro)
    expect(page.get_by_role("heading", name="Informations personnelles")).to_be_focused()
    expect(page.locator(".htmx-settling")).to_have_count(0)
    page.locator("input[name=last_name]").fill("")
    page.locator("input[name=postal_code]").fill("")

    page.get_by_role("button", name="Sauvegarder mes informations personnelles").click()
    last_name = page.locator("input[name=last_name]")
    expect(last_name).to_be_focused()
    expect(last_name).to_have_accessible_description("Ce champ est obligatoire.")


def test_create_user_email_change_describes_the_invalid_email(page, live_server, beneficiary):
    _open_profile_of(page, live_server, beneficiary)
    page.get_by_role("button", name="Changer mon adresse mail").click()
    email = page.locator("#account-email-section input[name=email]")
    expect(email).to_have_accessible_description(re.compile("^Format attendu"))
    email.fill(beneficiary.email)

    page.get_by_role("button", name="Changer d'adresse mail").click()
    expect(email).to_have_accessible_description(
        re.compile("Format attendu.* Cette adresse est déjà la vôtre.")
    )
    expect(email).to_be_focused()


def test_create_training_experience_focuses_its_missing_school_under_a_closed_list(
    page, live_server, beneficiary, school
):
    _open_profile_of(page, live_server, beneficiary)
    page.get_by_role("button", name="Ajouter une année").click()
    select_option(page, "Année*", "2023-2024")
    select_option(page, "Niveau*", "Terminale")

    page.get_by_role("button", name="Sauvegarder ma formation – nouvelle année").click()
    search = page.get_by_role("combobox", name="Ton établissement*")
    expect(search).to_be_focused()
    expect(search).to_have_attribute("aria-invalid", "true")
    expect(search).to_have_accessible_description(re.compile("établissement.*établissement"))
    expect(page.get_by_role("option", name=school.name)).to_have_count(0)


def test_destroy_user_focuses_the_confirmation_left_unchecked(page, live_server, pro):
    _open_profile_of(page, live_server, pro)
    page.get_by_role("button", name="Supprimer mon compte").click()

    page.get_by_role("button", name="Supprimer définitivement mon compte").click()
    confirmation = page.get_by_role("checkbox", name="Je confirme vouloir supprimer")
    expect(confirmation).to_be_focused()
    expect(confirmation).to_have_attribute("aria-invalid", "true")
    expect(confirmation).to_have_accessible_description(
        "Vous devez confirmer la suppression de votre compte."
    )
