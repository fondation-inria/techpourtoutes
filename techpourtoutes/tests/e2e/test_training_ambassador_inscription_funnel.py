import re

import pytest
from django.core import mail
from playwright.sync_api import expect

from techpourtoutes.models import Formation, FormationAction, School, TrainingAmbassador, User

from .helpers import pick, search_field, select_option

# These tests drive a real browser to cover what the view tests cannot: the school search and its
# free-text fallback, and a complete sign-up through HTMX, down to the welcome modal.


@pytest.fixture
def new_funnel_url(live_server):
    return f"{live_server.url}/coalition/devenir-ambassadrice-etudiante/inscription/new/"


@pytest.fixture
def partner_school(db):
    school = School(onisep_id="490", name="Université Paris-Saclay", acronym="UPSaclay")
    school.higher_ed = True
    school.training_ambassador_eligible = True
    school.save()
    formation = Formation(onisep_id="9701", name="Master Informatique", higher_ed=True)
    formation.save()
    FormationAction(onisep_id="69396", formation=formation, school=school).save()
    return school


def _reach_her_studies(page, new_funnel_url):
    page.goto(new_funnel_url)
    page.fill('input[name="email"]', "lina@example.com")
    page.get_by_role("button", name="Continuer").click()
    expect(_current_step(page)).to_have_value("identity")
    page.locator('input[name="civility"][value="Madame"]').check(force=True)
    page.fill('input[name="first_name"]', "Lina")
    page.fill('input[name="last_name"]', "Bernard")
    page.locator('input[name="manifeste_accepted"]').check(force=True)
    page.locator('input[name="terms_accepted"]').check(force=True)
    page.get_by_role("button", name="Continuer").click()
    expect(page.get_by_role("heading", name="Ambassadorat étudiant")).to_be_focused()


def _current_step(page):
    return page.locator('input[name="action"]:not([value="back"])')


def test_a_student_of_a_partner_school_joins_the_coalition(page, new_funnel_url, partner_school):
    _reach_her_studies(page, new_funnel_url)

    page.fill('input[name="birth_date"]', "2004-05-02")
    select_option(page, "Quel est votre niveau d'études actuel ?*", "Bac +3")
    pick(
        page,
        "Dans quel établissement étudiez-vous ?*",
        "saclay",
        "UPSaclay (Université Paris-Saclay)",
    )
    pick(page, "Quelle est votre formation ?*", "master", "Master Informatique")
    page.get_by_role("button", name="Rejoindre la coalition").click()

    expect(page.get_by_text("Saisissez le code reçu par mail")).to_be_visible()
    ambassador = TrainingAmbassador.objects.get(email="lina@example.com")
    assert ambassador.training_experiences.get().school == partner_school

    code_mail = next(
        m for m in mail.outbox if m.subject == "Ton code de connexion à TechPourToutes"
    )
    page.fill('input[name="code"]', re.search(r"\b(\d{6})\b", code_mail.body).group(1))
    page.get_by_role("button", name="Continuer").click()

    expect(page.get_by_text("Bienvenue dans la coalition !")).to_be_visible()
    expect(page).to_have_url(re.compile(r"/mon-compte/$"))


def test_a_student_whose_school_is_no_partner_may_join_the_program(
    page, new_funnel_url, partner_school
):
    # No partner any more: her studies are still searched in the whole higher-ed catalogue.
    partner_school.training_ambassador_eligible = False
    partner_school.save()
    _reach_her_studies(page, new_funnel_url)

    page.fill('input[name="birth_date"]', "2004-05-02")
    select_option(page, "Quel est votre niveau d'études actuel ?*", "Bac +3")
    pick(
        page,
        "Dans quel établissement étudiez-vous ?*",
        "saclay",
        "UPSaclay (Université Paris-Saclay)",
    )
    pick(page, "Quelle est votre formation ?*", "master", "Master Informatique")
    page.fill('input[name="phone"]', "0698765432")
    page.get_by_role("button", name="Rejoindre la coalition").click()
    dead_end = page.get_by_role(
        "heading", name="Votre école ne fait pas encore partie de TechPourToutes"
    )
    expect(dead_end).to_be_focused()

    # Back returns to her studies as she left them.
    page.get_by_role("button", name="Retour").click()
    expect(page.get_by_role("heading", name="Ambassadorat étudiant")).to_be_focused()
    expect(page.locator('input[name="birth_date"]')).to_have_value("2004-05-02")
    page.get_by_role("button", name="Rejoindre la coalition").click()
    expect(dead_end).to_be_focused()
    # Her studies said all the program needs.
    page.get_by_role("button", name="S'inscrire au programme").click()

    expect(page.get_by_text("Saisis le code reçu par mail")).to_be_visible()
    code_mail = next(
        m for m in mail.outbox if m.subject == "Ton code de connexion à TechPourToutes"
    )
    page.fill('input[name="code"]', re.search(r"\b(\d{6})\b", code_mail.body).group(1))
    page.get_by_role("button", name="Continuer").click()

    expect(page.get_by_text("Bienvenue au club !")).to_be_visible()
    beneficiary = User.objects.get(email="lina@example.com")
    assert beneficiary.is_beneficiary
    assert not beneficiary.is_training_ambassador
    assert beneficiary.phone == "+33698765432"
    assert beneficiary.training_experiences.get().school == partner_school


def test_a_student_whose_school_is_missing_reaches_the_dead_end_once_her_studies_are_sent(
    page, new_funnel_url, partner_school
):
    _reach_her_studies(page, new_funnel_url)

    page.fill('input[name="birth_date"]', "2004-05-02")
    select_option(page, "Quel est votre niveau d'études actuel ?*", "Bac +3")
    page.get_by_role("button", name="Je ne trouve pas mon établissement").click()
    search_field(page, "Dans quel établissement étudiez-vous ?*").fill("École du bout du monde")
    page.get_by_label("Quel est votre code postal ?").fill("29200")
    page.get_by_role("button", name="Je ne trouve pas ma formation").click()
    search_field(page, "Quelle est votre formation ?*").fill("Licence cybersécurité")
    page.get_by_role("button", name="Rejoindre la coalition").click()

    expect(
        page.get_by_role("heading", name="Votre école ne fait pas encore partie de TechPourToutes")
    ).to_be_focused()
    assert not User.objects.exists()
