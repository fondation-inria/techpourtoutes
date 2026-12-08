import pytest
from playwright.sync_api import expect

from techpourtoutes.models import (
    Beneficiary,
    Formation,
    FormationAction,
    Level,
    School,
    TrainingExperience,
)
from techpourtoutes.utils.school_year import current_school_year_start_date

from .helpers import (
    HIGH_SCHOOL_FORMATION_LABEL,
    HIGH_SCHOOL_LABEL,
    choose_study_status,
    pick,
    search_field,
    select_option,
    voltaire_teaching,
)

# These tests drive a real browser to cover what the view tests cannot: the JavaScript of the
# funnel — the school and formation autocompletes, the Alpine state of the fields — and complete
# sign-ups through HTMX, reload included.


_DIPLOMA_SCHOOL_LABEL = "Dans quel établissement étais-tu scolarisée ?"
_DIPLOMA_FORMATION_LABEL = "De quelle formation s'agit-il ?"


@pytest.fixture
def funnel_url(live_server):
    return f"{live_server.url}/inscription/"


def _complete_email_step(page, email="oceane@example.com"):
    expect(page.locator('input[name="action"]:not([value="back"])')).to_have_value("email")
    page.fill('input[name="email"]', email)
    page.get_by_role("button", name="Continuer").click()
    expect(page.locator('input[name="action"]:not([value="back"])')).to_have_value("identity")


def _complete_identity_step(page, birth_date="2005-01-01"):
    page.fill('input[name="first_name"]', "Océane")
    page.fill('input[name="last_name"]', "Durand")
    page.fill('input[name="birth_date"]', birth_date)
    page.locator('input[name="age_eligibility_accepted"]').check(force=True)
    page.locator('input[name="terms_accepted"]').check(force=True)
    page.get_by_role("button", name="Continuer").click()


def test_graduate_registers_with_her_last_diploma(page, funnel_url):
    _, formation = voltaire_teaching("Bac général")
    diploma_year = current_school_year_start_date().year - 3

    page.goto(funnel_url)
    _complete_email_step(page)
    _complete_identity_step(page)
    choose_study_status(page, "J'ai terminé mes études")

    select_option(page, "En quelle année", f"{diploma_year}-{diploma_year + 1}")
    # A diploma can come from either list, so no establishment is offered before the level.
    expect(search_field(page, _DIPLOMA_SCHOOL_LABEL)).to_have_count(0)
    select_option(page, "Quelle est la dernière année d'études que tu as validée ?", "Terminale")

    pick(page, _DIPLOMA_SCHOOL_LABEL, "voltaire", "Lycée Voltaire (75011)")
    pick(page, _DIPLOMA_FORMATION_LABEL, "bac", "Bac général")
    page.get_by_role("button", name="Rejoindre le club").click()

    expect(page.get_by_text("Saisis le code")).to_be_visible()
    experience = TrainingExperience.objects.get(
        user=Beneficiary.objects.get(email="oceane@example.com")
    )
    assert experience.school.uai == "0750001A"
    assert experience.level == Level.TERMINALE
    assert experience.formation == formation
    assert experience.start_date.year == diploma_year


def test_the_formation_field_waits_for_the_school(page, funnel_url):
    voltaire_teaching("Spécialité mathématiques")

    page.goto(funnel_url)
    _complete_email_step(page)
    _complete_identity_step(page)
    choose_study_status(page, "Je suis au collège ou au lycée")
    select_option(page, "En quelle classe es-tu ?", "Terminale")

    formation_field = search_field(page, HIGH_SCHOOL_FORMATION_LABEL)
    expect(formation_field).to_be_disabled()

    pick(page, HIGH_SCHOOL_LABEL, "voltaire", "Lycée Voltaire (75011)")

    expect(formation_field).to_be_enabled()


def test_clearing_the_school_empties_and_disables_the_formation(page, funnel_url):
    voltaire_teaching("Spécialité mathématiques")

    page.goto(funnel_url)
    _complete_email_step(page)
    _complete_identity_step(page)
    choose_study_status(page, "Je suis au collège ou au lycée")
    select_option(page, "En quelle classe es-tu ?", "Terminale")
    pick(page, HIGH_SCHOOL_LABEL, "voltaire", "Lycée Voltaire (75011)")
    pick(page, HIGH_SCHOOL_FORMATION_LABEL, "specialite", "Spécialité mathématiques")

    # The first clear button is the school's: dropping it must take the formation down with it.
    page.get_by_role("button", name="Effacer la sélection").first.click()

    expect(page.locator('input[name="formation_id"]')).to_have_value("")
    expect(search_field(page, HIGH_SCHOOL_FORMATION_LABEL)).to_be_disabled()


def test_changing_the_diploma_level_swaps_the_establishment_list(page, funnel_url):
    page.goto(funnel_url)
    _complete_email_step(page)
    _complete_identity_step(page)
    choose_study_status(page, "J'ai terminé mes études")

    # Each perimeter owns its own dropdown container, the higher-ed one suffixed "-sup".
    higher_ed_dropdown = page.locator('[id^="school-results-"][id$="-sup"]')

    select_option(page, "Quelle est la dernière année d'études que tu as validée ?", "Terminale")
    expect(page.get_by_text("Saisis le nom et/ou code postal de l'établissement")).to_be_visible()
    expect(higher_ed_dropdown).to_have_count(0)

    select_option(page, "Quelle est la dernière année d'études que tu as validée ?", "Bac +3")

    expect(page.get_by_text("Saisis le nom et/ou code postal de l'établissement")).to_have_count(0)
    expect(higher_ed_dropdown).to_have_count(1)


def test_high_schooler_registers_with_her_school(page, funnel_url):
    _, formation = voltaire_teaching("Spécialité mathématiques")
    requests = []
    page.on("request", lambda request: requests.append(request.url))

    page.goto(funnel_url)
    _complete_email_step(page)
    _complete_identity_step(page)
    choose_study_status(page, "Je suis au collège ou au lycée")

    select_option(page, "En quelle classe es-tu ?", "Terminale")
    pick(page, HIGH_SCHOOL_LABEL, "voltaire", "Lycée Voltaire (75011)")
    pick(page, HIGH_SCHOOL_FORMATION_LABEL, "specialite", "Spécialité mathématiques")
    page.get_by_role("button", name="Rejoindre le club").click()

    expect(page.get_by_text("Saisis le code")).to_be_visible()
    experience = TrainingExperience.objects.get(
        user=Beneficiary.objects.get(email="oceane@example.com")
    )
    assert experience.school.uai == "0750001A"
    assert experience.level == Level.TERMINALE
    assert experience.formation == formation
    assert experience.start_date == current_school_year_start_date()

    # The autocomplete fires from inside the funnel form: the collected answers must not ride
    # along on its own request, or they would end up in the query string of every search.
    searches = [url for url in requests if "recherche-etablissements" in url]
    assert searches
    assert not [url for url in searches if "oceane" in url]


def test_a_failed_submit_keeps_the_chosen_school_collapsed(page, funnel_url):
    voltaire_teaching("Spécialité mathématiques")

    page.goto(funnel_url)
    _complete_email_step(page)
    _complete_identity_step(page)
    choose_study_status(page, "Je suis au collège ou au lycée")
    select_option(page, "En quelle classe es-tu ?", "Terminale")
    pick(page, HIGH_SCHOOL_LABEL, "voltaire", "Lycée Voltaire (75011)")
    # The formation is left unpicked, so the step comes back with an error.
    page.get_by_role("button", name="Rejoindre le club").click()
    expect(page.get_by_text("Sélectionner une formation valide.")).to_be_visible()
    # htmx only wipes what Alpine computed once its settle phase runs, so the screen has to be
    # judged after it — an immediate assertion would pass on a state that lasts milliseconds.
    page.wait_for_timeout(300)

    # The re-rendered screen must show the school as chosen, not the search box reopened
    # underneath it.
    expect(search_field(page, HIGH_SCHOOL_LABEL)).to_be_hidden()
    expect(page.get_by_text("Lycée Voltaire (75011)")).to_be_visible()


def test_reload_keeps_progress(page, funnel_url):
    page.goto(funnel_url)
    _complete_email_step(page)
    _complete_identity_step(page)
    expect(page.locator('input[name="action"]:not([value="back"])')).to_have_value("study_status")

    page.reload()

    # The answers live in the session, so the reloaded page opens on the step she had reached.
    expect(page.locator('input[name="action"]:not([value="back"])')).to_have_value("study_status")
    expect(page.get_by_text("Océane")).to_be_visible()


def test_a_missing_school_frees_the_field_and_opens_the_whole_catalogue(page, funnel_url):
    voltaire_teaching("Spécialité mathématiques")
    elsewhere = Formation(onisep_id="9999", name="Bac pro maréchalerie", secondary=True)
    elsewhere.save()

    page.goto(funnel_url)
    _complete_email_step(page)
    _complete_identity_step(page)
    choose_study_status(page, "Je suis au collège ou au lycée")
    select_option(page, "En quelle classe es-tu ?", "Terminale")

    page.get_by_role("button", name="Je ne trouve pas mon établissement").click()
    search_field(page, HIGH_SCHOOL_LABEL).fill("Lycée du bout du monde")
    page.get_by_label("Quel est ton code postal ?").fill("29200")

    # No school to scope on: the formation stays usable and offers what no lycée teaches.
    pick(page, HIGH_SCHOOL_FORMATION_LABEL, "marechalerie", "Bac pro maréchalerie")
    page.get_by_role("button", name="Rejoindre le club").click()

    expect(page.get_by_text("Saisis le code")).to_be_visible()
    experience = TrainingExperience.objects.get(
        user=Beneficiary.objects.get(email="oceane@example.com")
    )
    assert experience.school is None
    assert experience.out_of_scope_school_name == "Lycée du bout du monde"
    assert experience.user.postal_code == "29200"
    assert experience.formation == elsewhere
    assert experience.level == Level.TERMINALE


def test_a_missing_school_keeps_the_formation_searchable_once_the_step_is_rejected(
    page, funnel_url
):
    page.goto(funnel_url)
    _complete_email_step(page)
    _complete_identity_step(page)
    choose_study_status(page, "Je suis au collège ou au lycée")
    select_option(page, "En quelle classe es-tu ?", "Terminale")

    page.get_by_role("button", name="Je ne trouve pas mon établissement").click()
    search_field(page, HIGH_SCHOOL_LABEL).fill("Lycée du bout du monde")
    page.get_by_label("Quel est ton code postal ?").fill("2920")
    page.get_by_role("button", name="Rejoindre le club").click()

    expect(page.get_by_text("Le code postal doit contenir 5 chiffres.")).to_be_visible()
    expect(search_field(page, HIGH_SCHOOL_LABEL)).to_have_value("Lycée du bout du monde")
    expect(search_field(page, HIGH_SCHOOL_FORMATION_LABEL)).to_be_enabled()


def test_a_postal_code_typed_before_going_back_to_the_search_is_not_sent(page, funnel_url):
    voltaire_teaching("Spécialité mathématiques")

    page.goto(funnel_url)
    _complete_email_step(page)
    _complete_identity_step(page)
    choose_study_status(page, "Je suis au collège ou au lycée")
    select_option(page, "En quelle classe es-tu ?", "Terminale")

    page.get_by_role("button", name="Je ne trouve pas mon établissement").click()
    page.get_by_label("Quel est ton code postal ?").fill("2920")
    page.get_by_role("button", name="Revenir à la recherche").click()
    pick(page, HIGH_SCHOOL_LABEL, "voltaire", "Lycée Voltaire (75011)")
    pick(page, HIGH_SCHOOL_FORMATION_LABEL, "specialite", "Spécialité mathématiques")
    page.get_by_role("button", name="Rejoindre le club").click()

    expect(page.get_by_text("Saisis le code")).to_be_visible()
    assert Beneficiary.objects.get(email="oceane@example.com").postal_code == ""


def test_both_records_missing_registers_on_free_text_alone(page, funnel_url):
    voltaire_teaching("Spécialité mathématiques")

    page.goto(funnel_url)
    _complete_email_step(page)
    _complete_identity_step(page)
    choose_study_status(page, "Je suis au collège ou au lycée")
    select_option(page, "En quelle classe es-tu ?", "Terminale")

    page.get_by_role("button", name="Je ne trouve pas mon établissement").click()
    search_field(page, HIGH_SCHOOL_LABEL).fill("Lycée du bout du monde")
    page.get_by_label("Quel est ton code postal ?").fill("29200")
    page.get_by_role("button", name="Je ne trouve pas ma formation").click()
    search_field(page, HIGH_SCHOOL_FORMATION_LABEL).fill("Bac pro maréchalerie")
    page.get_by_role("button", name="Rejoindre le club").click()

    expect(page.get_by_text("Saisis le code")).to_be_visible()
    experience = TrainingExperience.objects.get(
        user=Beneficiary.objects.get(email="oceane@example.com")
    )
    assert experience.school is None
    assert experience.out_of_scope_school_name == "Lycée du bout du monde"
    assert experience.user.postal_code == "29200"
    assert experience.formation is None
    assert experience.out_of_scope_formation_name == "Bac pro maréchalerie"
    assert experience.level == Level.TERMINALE


def _reach_the_training_ambassador_screen(page, funnel_url):
    school = School(onisep_id="490", name="Université Paris-Saclay", acronym="UPSaclay")
    school.higher_ed = True
    school.training_ambassador_eligible = True
    school.save()
    formation = Formation(onisep_id="9701", name="Master Informatique", higher_ed=True)
    formation.save()
    FormationAction(onisep_id="69396", formation=formation, school=school).save()
    page.goto(funnel_url)
    _complete_email_step(page)
    _complete_identity_step(page)
    choose_study_status(page, "Je fais des études supérieures")
    select_option(page, "Quel est ton niveau d'études actuel ?", "Bac +3")
    pick(page, HIGH_SCHOOL_LABEL, "saclay", "UPSaclay (Université Paris-Saclay)")
    pick(page, HIGH_SCHOOL_FORMATION_LABEL, "master", "Master Informatique")
    page.get_by_role("button", name="Rejoindre le club").click()
    expect(page.get_by_role("heading", name="Veux-tu devenir ambassadrice ?")).to_be_focused()


def test_a_student_of_a_partner_school_reads_the_ambassadorship_beside_the_form_and_takes_it(
    page, funnel_url
):
    _reach_the_training_ambassador_screen(page, funnel_url)

    expect(page.get_by_role("heading", name="Ambassadrice étudiante")).to_be_visible()
    expect(page.get_by_role("button", name="Ambassadrice étudiante")).to_be_hidden()
    page.fill('input[name="phone"]', "0698765432")
    page.get_by_role("button", name="Devenir ambassadrice").click()

    expect(page.get_by_text("Saisis le code")).to_be_visible()
    # The illustration takes the description's place again.
    expect(page.get_by_role("heading", name="Ambassadrice étudiante")).to_have_count(0)
    beneficiary = Beneficiary.objects.get(email="oceane@example.com")
    assert beneficiary.is_training_ambassador


def test_on_a_small_screen_the_ambassadorship_is_an_open_card_its_title_folds(page, funnel_url):
    page.set_viewport_size({"width": 390, "height": 844})
    _reach_the_training_ambassador_screen(page, funnel_url)

    step = page.locator("#funnel-step")
    accordion = step.get_by_role("button", name="Ambassadrice étudiante")
    description = step.get_by_text("Tu fais connaître à ta communauté")
    badge = step.get_by_text("Accompagnement dédié")
    expect(step.get_by_role("heading", level=2, name="Ambassadrice étudiante")).to_be_visible()
    expect(accordion).to_have_attribute("aria-expanded", "true")
    expect(description).to_be_visible()
    expect(page.locator("#funnel-aside")).to_be_hidden()
    accordion.click()
    expect(accordion).to_have_attribute("aria-expanded", "false")
    expect(description).to_be_hidden()
    expect(badge).to_be_hidden()
    expect(step.get_by_role("heading", level=2, name="Ambassadrice étudiante")).to_be_visible()


def test_a_student_of_a_partner_school_may_skip_the_ambassadorship(page, funnel_url):
    _reach_the_training_ambassador_screen(page, funnel_url)

    page.get_by_role("button", name="Passer").click()
    page.get_by_role("dialog").get_by_role("button", name="Passer").click()

    expect(page.get_by_text("Saisis le code")).to_be_visible()
    assert not Beneficiary.objects.get(email="oceane@example.com").is_training_ambassador
