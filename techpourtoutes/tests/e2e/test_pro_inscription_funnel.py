import re

import pytest
from django.core import mail
from playwright.sync_api import expect

from techpourtoutes.models import Pro

from .helpers import pick, select_option, voltaire_teaching

# These tests drive a real browser to cover what the view tests cannot: the Alpine state of the
# fields — the message shown with Autre, the structure name hidden without a structure — and a
# complete sign-up through HTMX.


@pytest.fixture
def new_funnel_url(live_server):
    return f"{live_server.url}/coalition/inscription/new/"


def _current_step(page):
    return page.locator('input[name="action"]:not([value="back"])')


def _complete_email_and_identity(page):
    page.fill('input[name="email"]', "hedy@example.com")
    page.get_by_role("button", name="Continuer").click()
    expect(_current_step(page)).to_have_value("identity")
    page.locator('input[name="civility"][value="Madame"]').check(force=True)
    page.fill('input[name="first_name"]', "Hedy")
    page.fill('input[name="last_name"]', "Lamarr")
    page.locator('input[name="manifeste_accepted"]').check(force=True)
    page.locator('input[name="terms_accepted"]').check(force=True)
    page.get_by_role("button", name="Continuer").click()
    expect(_current_step(page)).to_have_value("engagements")
    # Once the step settles, its title takes the focus: acting before would lose it.
    expect(page.get_by_role("heading", name="Choisissez vos engagements")).to_be_focused()


def test_a_step_focuses_the_first_choice_of_a_group_left_empty(page, new_funnel_url):
    page.goto(new_funnel_url)
    page.fill('input[name="email"]', "hedy@example.com")
    page.get_by_role("button", name="Continuer").click()
    expect(_current_step(page)).to_have_value("identity")
    expect(page.get_by_role("heading", name="Rejoignez la coalition")).to_be_focused()

    page.get_by_role("button", name="Continuer").click()

    expect(page.get_by_role("radio", name="Madame")).to_be_focused()


def test_retired_sponsor_joins_with_a_message_for_the_team(page, new_funnel_url):
    page.goto(f"{new_funnel_url}?engagement=sponsor")
    _complete_email_and_identity(page)

    expect(page.locator('input[value="sponsor"]')).to_be_checked()
    message = page.locator('textarea[name="message"]')
    expect(message).to_be_hidden()
    page.get_by_text("Autre", exact=True).click()
    message.fill("Je peux aussi relire des CV.")
    page.get_by_role("button", name="Continuer").click()
    expect(_current_step(page)).to_have_value("additional_information")

    structure_name = page.locator('input[name="structure_name"]')
    expect(structure_name).to_be_hidden()
    select_option(page, "Dans quel type de structure travaillez-vous ?*", "Entreprise")
    expect(structure_name).to_be_visible()
    select_option(page, "Dans quel type de structure travaillez-vous ?*", "Je suis à la retraite")
    expect(structure_name).to_be_hidden()
    page.fill('input[name="job_title"]', "Ingénieure")
    page.fill('input[name="phone"]', "0612345678")
    page.fill('input[name="postal_code"]', "75011")
    page.get_by_role("button", name="Rejoindre la coalition").click()

    expect(page.get_by_text("Saisissez le code reçu par mail")).to_be_visible()
    pro = Pro.objects.get(email="hedy@example.com")
    assert pro.engagements == ["sponsor"]
    assert pro.structure_type == "retired"
    assert any("Je peux aussi relire des CV." in m.body for m in mail.outbox)

    welcome = next(m for m in mail.outbox if m.to == ["hedy@example.com"])
    page.fill('input[name="code"]', re.search(r"\b(\d{6})\b", welcome.body).group(1))
    page.get_by_role("button", name="Continuer").click()

    expect(page.get_by_text("Bienvenue dans la coalition !")).to_be_visible()
    expect(page).to_have_url(re.compile(r"/mon-compte/$"))


def test_a_teacher_picks_her_school_where_others_name_their_structure(page, new_funnel_url):
    voltaire_teaching("Bac général")
    page.goto(f"{new_funnel_url}?engagement=internships")
    _complete_email_and_identity(page)
    page.get_by_role("button", name="Continuer").click()
    expect(_current_step(page)).to_have_value("additional_information")

    structure_type = "Dans quel type de structure travaillez-vous ?*"
    missing_school = page.get_by_placeholder("Saisir le nom de l'établissement")
    select_option(page, structure_type, "Établissement du supérieur")
    page.get_by_role("button", name="Je ne trouve pas mon établissement").click()
    expect(missing_school).to_be_visible()
    select_option(page, structure_type, "Entreprise")
    expect(missing_school).to_have_count(0)
    expect(page.locator('input[name="structure_name"]')).to_be_visible()
    select_option(page, structure_type, "Collège ou lycée")
    pick(page, "Dans quel établissement travaillez-vous ?*", "voltaire", "Lycée Voltaire (75011)")
    page.fill('input[name="job_title"]', "Enseignante")
    page.fill('input[name="phone"]', "0612345678")
    page.fill('input[name="postal_code"]', "75011")
    page.get_by_role("button", name="Rejoindre la coalition").click()

    expect(page.get_by_text("Saisissez le code reçu par mail")).to_be_visible()
    pro = Pro.objects.get(email="hedy@example.com")
    assert pro.structure_type == "school"
    assert pro.structure_name == "Lycée Voltaire"
