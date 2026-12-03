import pytest
from django.urls import reverse

from techpourtoutes.models import Formation, FormationAction, School


def search_schools(client, scope, **params):
    return client.get(reverse("search_schools"), {"scope": scope, **params})


def search_formations(client, school, scope="secondary", **params):
    return client.get(
        reverse("search_formations"), {"school_id": str(school.pk), "scope": scope, **params}
    )


@pytest.fixture
def schools(db):
    School(onisep_id="1", name="Lycée Voltaire", postal_code="75011", secondary=True).save()
    School(onisep_id="2", name="Collège Jean Moulin", postal_code="69003", secondary=True).save()
    School(onisep_id="3", name="Lycée Henri IV", postal_code="75005", secondary=True).save()
    School(
        onisep_id="4", name="Lycée privée La Providence", postal_code="44000", secondary=True
    ).save()


@pytest.fixture
def higher_ed_schools(db):
    School(
        onisep_id="10", name="Université de Technologie de Troyes", acronym="UTT", higher_ed=True
    ).save()
    School(onisep_id="11", name="École polytechnique", acronym="X", higher_ed=True).save()
    School(
        onisep_id="12",
        name="VetAgro Sup établissement",
        acronym="VetAgro Sup",
        higher_ed=True,
        training_ambassador_eligible=True,
    ).save()


@pytest.fixture
def homonym_schools(db):
    """Two campuses share a name; only the first one is on the ambassador list."""
    School(
        onisep_id="20",
        name="ESSCA School of Management",
        acronym="ESSCA",
        postal_code="49000",
        city="Angers",
        higher_ed=True,
        training_ambassador_eligible=True,
    ).save()
    School(
        onisep_id="21",
        name="ESSCA School of Management",
        acronym="ESSCA",
        postal_code="69007",
        city="Lyon",
        higher_ed=True,
    ).save()
    School(
        onisep_id="22",
        name="Audencia Business School",
        acronym="Audencia",
        postal_code="44000",
        city="Nantes",
        higher_ed=True,
        training_ambassador_eligible=True,
    ).save()


@pytest.mark.django_db
def test_search_without_a_scope_is_rejected(client, schools):
    assert client.get(reverse("search_schools"), {"q": "voltaire"}).status_code == 400


@pytest.mark.django_db
def test_search_with_an_unknown_scope_is_rejected(client, schools):
    assert search_schools(client, "inconnu", q="voltaire").status_code == 400


@pytest.mark.django_db
def test_search_schools_matches_by_name(client, schools):
    response = search_schools(client, "secondary", q="voltaire")

    assert response.status_code == 200
    content = response.content.decode()
    assert "Lycée Voltaire" in content
    assert "Collège Jean Moulin" not in content


@pytest.mark.django_db
def test_search_schools_matches_by_postal_code(client, schools):
    content = search_schools(client, "secondary", q="750").content.decode()

    assert "Lycée Voltaire" in content
    assert "Lycée Henri IV" in content
    assert "Collège Jean Moulin" not in content


@pytest.mark.django_db
def test_search_schools_multi_word_is_order_independent(client, schools):
    content = search_schools(client, "secondary", q="lycée la providence").content.decode()

    assert "Lycée privée La Providence" in content
    assert "Lycée Voltaire" not in content


@pytest.mark.django_db
def test_search_schools_is_accent_insensitive(client, schools):
    content = search_schools(client, "secondary", q="providence lycee privee").content.decode()

    assert "Lycée privée La Providence" in content
    assert "Lycée Voltaire" not in content


@pytest.mark.django_db
def test_search_schools_empty_query_returns_first_page(client, schools):
    content = search_schools(client, "secondary", q="").content.decode()

    assert "Lycée Voltaire" in content
    assert "Collège Jean Moulin" in content


@pytest.mark.django_db
def test_search_schools_renders_the_postal_code(client, schools):
    content = search_schools(client, "secondary", q="voltaire").content.decode()

    assert "Lycée Voltaire (75011)" in content


@pytest.mark.django_db
def test_search_schools_ignores_the_higher_ed_only_schools(client, schools, higher_ed_schools):
    content = search_schools(client, "secondary", q="polytechnique").content.decode()

    assert "École polytechnique" not in content
    assert "Aucun établissement trouvé" in content


@pytest.mark.django_db
def test_search_higher_ed_schools_matches_by_acronym(client, higher_ed_schools):
    response = search_schools(client, "higher_ed", q="UTT")

    assert response.status_code == 200
    content = response.content.decode()
    assert "Université de Technologie de Troyes" in content
    assert "École polytechnique" not in content


@pytest.mark.django_db
def test_search_higher_ed_schools_matches_by_name(client, higher_ed_schools):
    content = search_schools(client, "higher_ed", q="polytechnique").content.decode()

    assert "École polytechnique" in content
    assert "Université de Technologie de Troyes" not in content


@pytest.mark.django_db
def test_search_higher_ed_schools_is_accent_insensitive(client, higher_ed_schools):
    content = search_schools(client, "higher_ed", q="ecole polytechnique").content.decode()

    assert "École polytechnique" in content


@pytest.mark.django_db
def test_search_higher_ed_schools_renders_the_acronym_and_the_name(client, higher_ed_schools):
    content = search_schools(client, "higher_ed", q="UTT").content.decode()

    assert "UTT (Université de Technologie de Troyes)" in content


@pytest.mark.django_db
def test_search_higher_ed_schools_locates_the_homonyms(client, homonym_schools):
    content = search_schools(client, "higher_ed", q="essca").content.decode()

    assert "ESSCA (ESSCA School of Management) - 49000 Angers" in content
    assert "ESSCA (ESSCA School of Management) - 69007 Lyon" in content


@pytest.mark.django_db
def test_search_higher_ed_schools_leaves_a_unique_name_bare(client, homonym_schools):
    content = search_schools(client, "higher_ed", q="audencia").content.decode()

    assert "Audencia (Audencia Business School)" in content
    assert "44000 Nantes" not in content


@pytest.mark.django_db
def test_search_higher_ed_schools_ignores_a_homonym_of_another_perimeter(client, homonym_schools):
    School(onisep_id="30", name="Audencia Business School", secondary=True).save()

    content = search_schools(client, "higher_ed", q="audencia").content.decode()

    assert "44000 Nantes" not in content


@pytest.mark.django_db
def test_training_ambassador_scope_locates_the_homonyms_of_its_own_list(client, homonym_schools):
    """Only the Angers campus is eligible: within that perimeter its name is unique."""
    content = search_schools(client, "training_ambassador", q="essca").content.decode()

    assert "ESSCA (ESSCA School of Management)" in content
    assert "49000 Angers" not in content


@pytest.mark.django_db
def test_search_schools_never_locates_the_secondary_homonyms(client):
    for onisep_id, postal_code, city in [("1", "69003", "Lyon"), ("2", "75011", "Paris")]:
        School(
            onisep_id=onisep_id,
            name="Collège Jean Moulin",
            postal_code=postal_code,
            city=city,
            secondary=True,
        ).save()

    content = search_schools(client, "secondary", q="moulin").content.decode()

    assert "Collège Jean Moulin (69003)" in content
    assert "Collège Jean Moulin (75011)" in content
    assert "Lyon" not in content


@pytest.mark.django_db
def test_search_higher_ed_schools_does_not_match_a_postal_code(client, higher_ed_schools):
    School.objects.filter(onisep_id="11").update(postal_code="91120")

    content = search_schools(client, "higher_ed", q="911").content.decode()

    assert "École polytechnique" not in content


@pytest.mark.django_db
def test_training_ambassador_scope_only_offers_the_eligible_schools(client, higher_ed_schools):
    content = search_schools(client, "training_ambassador", q="").content.decode()

    assert "VetAgro Sup" in content
    assert "École polytechnique" not in content


@pytest.mark.django_db
def test_search_schools_paginates_with_next_page_sentinel(client):
    for i in range(25):
        School(onisep_id=str(i), name=f"Lycée {i:02d}", postal_code="75001", secondary=True).save()

    first = search_schools(client, "secondary", q="lycée").content.decode()
    assert first.count("hover:bg-primary/20") == 20
    assert "page=2" in first
    assert "scope=secondary" in first

    second = search_schools(client, "secondary", q="lycée", page="2").content.decode()
    assert second.count("hover:bg-primary/20") == 5
    assert "page=3" not in second


@pytest.mark.django_db
def test_the_sentinel_observes_the_dropdown_it_belongs_to(client):
    for i in range(25):
        School(onisep_id=str(i), name=f"Lycée {i:02d}", secondary=True).save()

    content = search_schools(client, "secondary", q="lycée", unique_id="abc123").content.decode()

    assert "root:#school-results-abc123" in content
    assert "unique_id=abc123" in content


@pytest.mark.django_db
def test_search_formations_without_a_scope_is_rejected(client):
    response = client.get(reverse("search_formations"), {"school_id": "", "q": "bac"})

    assert response.status_code == 400


@pytest.mark.django_db
def test_search_formations_with_an_unknown_scope_is_rejected(client):
    response = client.get(reverse("search_formations"), {"school_id": "", "scope": "inconnu"})

    assert response.status_code == 400


@pytest.mark.django_db
def test_search_formations_without_a_school_offers_the_whole_scoped_catalogue(client):
    Formation(onisep_id="1", name="Bac professionnel", secondary=True).save()
    Formation(onisep_id="2", name="Diplôme d'ingénieur", secondary=True).save()

    content = client.get(
        reverse("search_formations"), {"school_id": "", "scope": "secondary"}
    ).content.decode()

    assert "Bac professionnel" in content
    assert "ingénieur" in content


@pytest.mark.django_db
def test_search_formations_secondary_scope_excludes_higher_ed_formations(client):
    Formation(onisep_id="1", name="Bac professionnel", secondary=True).save()
    Formation(onisep_id="2", name="Diplôme d'ingénieur", higher_ed=True).save()

    content = client.get(
        reverse("search_formations"), {"school_id": "", "scope": "secondary"}
    ).content.decode()

    assert "Bac professionnel" in content
    assert "ingénieur" not in content


@pytest.mark.django_db
def test_search_formations_higher_ed_scope_excludes_secondary_formations(client):
    Formation(onisep_id="1", name="Bac professionnel", secondary=True).save()
    Formation(onisep_id="2", name="Diplôme d'ingénieur", higher_ed=True).save()

    content = client.get(
        reverse("search_formations"), {"school_id": "", "scope": "higher_ed"}
    ).content.decode()

    assert "Bac professionnel" not in content
    assert "ingénieur" in content


@pytest.mark.django_db
def test_search_formations_with_an_unknown_school_is_rejected(client):
    response = client.get(
        reverse("search_formations"),
        {"school_id": "00000000-0000-0000-0000-000000000000", "scope": "secondary"},
    )

    assert response.status_code == 400


@pytest.mark.django_db
def test_search_formations_only_offers_what_the_school_teaches(client, school):
    taught = Formation(onisep_id="1", name="Bac professionnel", secondary=True)
    taught.save()
    Formation(onisep_id="2", name="Diplôme d'ingénieur", secondary=True).save()
    FormationAction(onisep_id="69395", formation=taught, school=school).save()

    content = search_formations(client, school).content.decode()

    assert "Bac professionnel" in content
    assert "ingénieur" not in content


@pytest.mark.django_db
def test_search_formations_offers_what_the_affiliated_schools_teach(client, higher_ed_school):
    affiliated = School(
        onisep_id="1967",
        name="EFREI Paris - campus de Villejuif",
        parent_onisep_id=higher_ed_school.onisep_id,
        higher_ed=True,
    )
    affiliated.save()
    formation = Formation(onisep_id="1", name="Diplôme d'ingénieur", higher_ed=True)
    formation.save()
    FormationAction(onisep_id="69395", formation=formation, school=affiliated).save()

    content = search_formations(client, higher_ed_school, scope="higher_ed").content.decode()

    assert "ingénieur" in content


@pytest.mark.django_db
def test_search_formations_falls_back_to_the_whole_catalogue(client, school):
    Formation(onisep_id="1", name="Bac professionnel", secondary=True).save()
    Formation(onisep_id="2", name="Diplôme d'ingénieur", secondary=True).save()

    content = search_formations(client, school).content.decode()

    assert "Bac professionnel" in content
    assert "ingénieur" in content


@pytest.mark.django_db
def test_search_formations_is_accent_insensitive(client, school):
    Formation(onisep_id="1", name="Diplôme d'État d'infirmier", secondary=True).save()

    content = search_formations(client, school, q="diplome etat").content.decode()

    assert "infirmier" in content


@pytest.mark.django_db
def test_search_formations_keeps_an_unmatched_query_empty(client, school):
    taught = Formation(onisep_id="1", name="Bac professionnel", secondary=True)
    taught.save()
    Formation(onisep_id="2", name="Diplôme d'ingénieur", secondary=True).save()
    FormationAction(onisep_id="69395", formation=taught, school=school).save()

    content = search_formations(client, school, q="ingénieur").content.decode()

    assert "ingénieur" not in content
    assert "Aucune formation trouvée" in content


@pytest.mark.django_db
def test_search_formations_paginates_with_next_page_sentinel(client, school):
    for i in range(25):
        Formation(onisep_id=str(i), name=f"Bac professionnel {i:02d}", secondary=True).save()

    first = search_formations(client, school, q="bac").content.decode()
    assert first.count("hover:bg-primary/20") == 20
    assert "page=2" in first
    assert f"school_id={school.pk}" in first

    second = search_formations(client, school, q="bac", page="2").content.decode()
    assert second.count("hover:bg-primary/20") == 5
    assert "page=3" not in second


@pytest.mark.django_db
def test_the_formation_sentinel_observes_the_dropdown_it_belongs_to(client, school):
    for i in range(25):
        Formation(onisep_id=str(i), name=f"Bac professionnel {i:02d}", secondary=True).save()

    content = search_formations(client, school, q="bac", unique_id="abc123").content.decode()

    assert "root:#formation-results-abc123" in content
    assert "unique_id=abc123" in content


@pytest.mark.django_db
def test_school_search_escapes_reflected_value_for_js_context(client, pro):
    # On a failed POST the form re-renders with the submitted school_label interpolated
    # into the Alpine x-data JS strings. escapejs emits ' for a single quote (safe in
    # the JS context); plain HTML autoescaping would emit &#x27; which the browser decodes
    # back to a real quote, breaking out of the string.
    client.force_login(pro.user)
    response = client.post(
        reverse("create_pro_engagement", args=["workshops"]), {"workshop-school_label": "Test'X"}
    )

    assert response.status_code == 200
    content = response.content.decode()
    assert "Test\\u0027X" in content
    assert "Test&#x27;X" not in content


@pytest.mark.django_db
def test_higher_ed_school_search_escapes_reflected_value_for_js_context(client, pro):
    client.force_login(pro.user)
    response = client.post(
        reverse("create_pro_engagement", args=["training_ambassador"]), {"school_label": "Test'X"}
    )

    assert response.status_code == 200
    content = response.content.decode()
    assert "Test\\u0027X" in content
    assert "Test&#x27;X" not in content


ADDRESS_FEATURE = {
    "properties": {
        "id": "80021_6590_00008",
        "label": "8 Boulevard du Port 80000 Amiens",
        "name": "8 Boulevard du Port",
        "postcode": "80000",
        "city": "Amiens",
        "citycode": "80021",
    },
    "geometry": {"coordinates": [2.29009, 49.897443]},
}


def test_address_search_renders_a_selectable_row(client, mock_geocoding):
    mock_geocoding(addresses=[ADDRESS_FEATURE])

    response = client.get(reverse("search_addresses"), {"q": "8 boulevard du port"})

    content = response.content.decode()
    assert "8 Boulevard du Port 80000 Amiens" in content
    assert "80021_6590_00008" in content
    assert "HX-Trigger" not in response


POI_FEATURE = {
    "properties": {
        "_type": "poi",
        "toponym": "Station F",
        "postcode": ["75013"],
        "city": ["Paris 13e Arrondissement", "Paris"],
        "citycode": ["75113", "75056"],
        "score": 0.31,
    },
    "geometry": {"coordinates": [2.371699, 48.833436]},
}


def test_address_search_renders_venues_and_streets_in_one_flat_list(client, mock_geocoding):
    """Both kinds are selectable rows of the same list — the venue leads because no street
    here looks like a typed address."""
    weak = ADDRESS_FEATURE["properties"] | {"score": 0.34}
    mock_geocoding(addresses=[ADDRESS_FEATURE | {"properties": weak}], pois=[POI_FEATURE])

    content = client.get(reverse("search_addresses"), {"q": "station f paris"}).content.decode()

    assert content.index("Station F") < content.index("8 Boulevard du Port")
    assert "poiName: 'Station F'" in content
    assert content.count('role="option"') == 2
    assert 'role="presentation"' not in content


def test_address_search_announces_an_unreachable_api(client, httpx_mock):
    """The component only offers manual entry once it hears the API is down."""
    httpx_mock.add_response(status_code=503)

    response = client.get(reverse("search_addresses"), {"q": "8 boulevard du port"})

    assert response["HX-Trigger"] == "addressApiDown"
    assert "indisponible" in response.content.decode()


def test_address_search_does_not_announce_a_refused_query_as_an_outage(client, httpx_mock):
    """A rejected query is the user's, not the API's: manual entry would be the wrong answer."""
    httpx_mock.add_response(status_code=400)

    response = client.get(reverse("search_addresses"), {"q": "... rue"})

    assert "HX-Trigger" not in response
    assert "Aucune adresse trouvée" in response.content.decode()


def test_address_search_says_when_nothing_matches(client, mock_geocoding):
    mock_geocoding()

    response = client.get(reverse("search_addresses"), {"q": "adresse introuvable"})

    assert "Aucune adresse trouvée" in response.content.decode()
    assert "HX-Trigger" not in response


def test_address_search_escapes_reflected_value_for_js_context(client, mock_geocoding):
    # The label is interpolated into the Alpine `select({...})` call, so a quote has to leave
    # as ' rather than close the JS string. The visible row text stays HTML-escaped.
    properties = ADDRESS_FEATURE["properties"] | {"label": "Rue d'X"}
    mock_geocoding(addresses=[ADDRESS_FEATURE | {"properties": properties}])

    content = client.get(reverse("search_addresses"), {"q": "rue"}).content.decode()

    assert "label: 'Rue d\\u0027X'" in content
    assert "label: 'Rue d'X'" not in content
