from playwright.sync_api import expect

from techpourtoutes.tests.birth_dates import birth_date_for_age
from techpourtoutes.tests.e2e.helpers import select_option


def test_a_training_ambassador_completes_her_profile_before_going_anywhere(
    page, live_server, training_ambassador
):
    page.goto(f"{live_server.url}/se-connecter/token/{training_ambassador.issue_login_token()}/")
    modal = page.get_by_role("dialog", name="Mise à jour de votre profil")
    expect(modal).to_be_visible()

    page.keyboard.press("Escape")
    expect(modal).to_be_visible()

    page.get_by_label("Date de naissance").fill(birth_date_for_age(22).isoformat())
    select_option(page, "Niveau actuel d'étude", "Bac +3")
    page.get_by_role("button", name="Compléter mon profil").click()

    expect(modal).to_have_count(0)
    expect(page.get_by_text("Retrouve tes informations personnelles")).to_be_visible()
