import pytest
from playwright.sync_api import expect

STRUCTURE_TYPE = "Type de structure*"
SCHOOL = "Établissement*"


@pytest.fixture
def profile(page, live_server, pro):
    pro.structure_type = "company"
    pro.save()
    page.goto(f"{live_server.url}/se-connecter/token/{pro.issue_login_token()}/")
    page.goto(f"{live_server.url}/mon-compte/profil/")
    page.get_by_role("button", name="Modifier les informations personnelles").click()
    expect(page.get_by_role("heading", name="Informations personnelles")).to_be_focused()
    expect(page.locator(".htmx-settling")).to_have_count(0)
    return page


def _structure_type(page):
    return page.get_by_role("combobox", name=STRUCTURE_TYPE)


def _active_option(page, combobox):
    active = page.locator("[role=option][data-active]")
    expect(active).to_have_count(1)
    expect(combobox).to_have_attribute("aria-activedescendant", active.get_attribute("id"))
    return active


def _expect_value(combobox, value):
    expect(combobox).to_match_aria_snapshot(f'- combobox "{STRUCTURE_TYPE}": {value}')


def _posted_structure_type(page):
    return page.locator('input[type="hidden"][name="structure_type"]')


def test_a_list_names_its_value_and_its_options(profile):
    combobox = _structure_type(profile)

    _expect_value(combobox, "Entreprise")
    expect(combobox).to_have_attribute("aria-expanded", "false")
    combobox.click()
    listbox = profile.get_by_role("listbox", name=STRUCTURE_TYPE)
    expect(listbox).to_be_visible()
    expect(combobox).to_have_attribute("aria-controls", listbox.get_attribute("id"))
    expect(listbox.get_by_role("option", name="Entreprise")).to_have_attribute(
        "aria-selected", "true"
    )
    expect(listbox.locator("button, [tabindex]")).to_have_count(0)


def test_the_arrows_open_the_list_on_its_value_and_move_through_it(profile):
    combobox = _structure_type(profile)
    combobox.focus()

    combobox.press("ArrowDown")
    expect(combobox).to_have_attribute("aria-expanded", "true")
    expect(_active_option(profile, combobox)).to_have_text("Entreprise")
    combobox.press("ArrowDown")
    following = _active_option(profile, combobox).inner_text()
    combobox.press("Enter")

    expect(combobox).to_have_attribute("aria-expanded", "false")
    expect(combobox).to_be_focused()
    _expect_value(combobox, following)
    expect(_posted_structure_type(profile)).not_to_have_value("company")


def test_space_opens_the_list_once(profile):
    combobox = _structure_type(profile)
    combobox.focus()

    combobox.press(" ")

    expect(combobox).to_have_attribute("aria-expanded", "true")


def test_home_and_end_reach_the_first_and_the_last_option(profile):
    combobox = _structure_type(profile)
    combobox.focus()
    options = profile.get_by_role("listbox", name=STRUCTURE_TYPE).get_by_role("option")

    combobox.press("End")
    expect(_active_option(profile, combobox)).to_have_text(options.last.inner_text())
    combobox.press("Home")
    expect(_active_option(profile, combobox)).to_have_text(options.first.inner_text())


def test_a_letter_reaches_the_first_option_it_begins(profile):
    combobox = _structure_type(profile)
    combobox.focus()

    combobox.press("a")

    expect(combobox).to_have_attribute("aria-expanded", "true")
    expect(_active_option(profile, combobox)).to_have_text("Association")


def test_escape_closes_the_list_without_changing_the_value(profile):
    combobox = _structure_type(profile)
    combobox.focus()
    combobox.press("ArrowDown")
    combobox.press("ArrowDown")

    combobox.press("Escape")

    expect(combobox).to_have_attribute("aria-expanded", "false")
    _expect_value(combobox, "Entreprise")
    expect(combobox).to_be_focused()


def test_tab_keeps_the_option_reached_and_moves_on(profile):
    combobox = _structure_type(profile)
    combobox.focus()
    combobox.press("ArrowDown")
    combobox.press("ArrowDown")
    reached = _active_option(profile, combobox).inner_text()

    combobox.press("Tab")

    _expect_value(combobox, reached)
    expect(combobox).not_to_be_focused()
    expect(combobox).to_have_attribute("aria-expanded", "false")


def test_the_mouse_picks_as_before_without_marking_an_active_option(profile):
    combobox = _structure_type(profile)

    combobox.click()
    expect(profile.locator("[data-active]")).to_have_count(0)
    profile.get_by_role("option", name="Association", exact=True).click()

    _expect_value(combobox, "Association")
    expect(_posted_structure_type(profile)).to_have_value("association")


@pytest.fixture
def school_search(profile, school):
    profile.get_by_role("combobox", name=STRUCTURE_TYPE).click()
    profile.get_by_role("option", name="Collège ou lycée", exact=True).click()
    search = profile.get_by_role("combobox", name=SCHOOL)
    with profile.expect_response(lambda response: "q=Volt" in response.url):
        search.fill("Volt")
    return search


def test_a_search_tells_how_many_results_it_found(profile, school_search):
    expect(school_search).to_have_attribute("aria-expanded", "true")
    expect(school_search).to_have_attribute("aria-autocomplete", "list")
    expect(profile.get_by_role("status").filter(has_text="résultat")).to_have_text("1 résultat")
    listbox = profile.get_by_role("listbox", name=SCHOOL)
    expect(school_search).to_have_attribute("aria-controls", listbox.get_attribute("id"))
    expect(listbox.locator("button, [tabindex]")).to_have_count(0)


def test_the_arrows_reach_a_result_while_she_keeps_typing_in_the_search(profile, school_search):
    school_search.press("ArrowDown")

    expect(_active_option(profile, school_search)).to_have_text("Lycée Voltaire (75011)")
    expect(school_search).to_be_focused()
    school_search.press("Enter")

    expect(profile.get_by_role("button", name="Lycée Voltaire (75011)")).to_be_visible()
    expect(profile.get_by_role("listbox", name=SCHOOL)).to_be_hidden()


def test_escape_closes_the_results(profile, school_search):
    school_search.press("Escape")

    expect(school_search).to_have_attribute("aria-expanded", "false")
    expect(school_search).to_have_value("Volt")


def test_a_chosen_result_hands_the_focus_to_its_cross_named_after_it(profile, school_search):
    school_search.press("ArrowDown")
    school_search.press("Enter")

    cross = profile.get_by_role("button", name="Effacer l'établissement Lycée Voltaire (75011)")
    expect(cross).to_be_focused()
    expect(profile.get_by_role("status").filter(has_text="résultat")).to_have_count(0)
    box = cross.bounding_box()
    assert box["width"] >= 24 and box["height"] >= 24


def test_the_label_of_a_chosen_result_leads_to_its_cross(profile, school_search):
    profile.get_by_role("option", name="Lycée Voltaire (75011)").click()
    profile.get_by_role("heading", name="Informations personnelles").focus()

    profile.locator("label", has_text=SCHOOL).click()

    expect(profile.get_by_role("button", name="Effacer l'établissement")).to_be_focused()


def test_the_cross_empties_the_search_and_returns_to_it(profile, school_search):
    school_search.press("ArrowDown")
    school_search.press("Enter")
    expect(profile.get_by_role("button", name="Effacer l'établissement")).to_be_focused()

    profile.keyboard.press("Enter")

    expect(school_search).to_be_focused()
    expect(school_search).to_have_value("")
