"""Browser-driving helpers shared by the two beneficiary funnels.

Both funnels render the same field partials, so the steps they have in common are driven the
same way: pick a study status, pick a level, pick a school and its formation.
"""

from urllib.parse import parse_qs, urlparse

from techpourtoutes.models import Formation, FormationAction, School

HIGH_SCHOOL_LABEL = "Dans quel établissement étudies-tu ?"
HIGH_SCHOOL_FORMATION_LABEL = "Quelle est ta formation ?"


def voltaire_teaching(formation_name):
    """A lycée and the one formation it delivers, as the imports would have linked them."""
    school = School(
        onisep_id="14008",
        uai="0750001A",
        name="Lycée Voltaire",
        postal_code="75011",
        secondary=True,
    )
    school.save()
    formation = Formation(onisep_id="7118", name=formation_name, secondary=True)
    formation.save()
    FormationAction(onisep_id="69395", formation=formation, school=school).save()
    return school, formation


def choose_study_status(page, label):
    page.get_by_text(label).click()
    page.get_by_role("button", name="Continuer").click()


def select_option(page, label, option):
    page.get_by_role("combobox", name=label).click()
    page.get_by_role("option", name=option, exact=True).click()


def search_field(page, label):
    """Both comboboxes post under `q`: only their label tells them apart."""
    return page.get_by_role("combobox", name=label).or_(page.get_by_role("textbox", name=label))


def pick(page, label, query, option):
    """Picks among the results of `query` itself, as one waits to see them. The option may
    already show among those of the search run on focus: picked then, the search of `query`
    would still be running as the next screen is submitted, and its save of the session would
    overwrite the answers that screen saved meanwhile."""
    with page.expect_response(lambda response: _searches(response, query)):
        search_field(page, label).fill(query)
    page.get_by_role("option", name=option, exact=True).click()


def _searches(response, query):
    return parse_qs(urlparse(response.url).query).get("q") == [query]
