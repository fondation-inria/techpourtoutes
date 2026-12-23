import pytest
from playwright.sync_api import expect


@pytest.mark.parametrize(
    "path, button",
    [
        ("/bientot-disponible/", "S'inscrire"),
        ("/stages-alternances-emplois/?category=seconde_internship", "Être informée"),
    ],
)
def test_asking_to_be_notified_shows_the_error_without_reloading_the_page_then_thanks_her(
    page, live_server, path, button
):
    page.goto(f"{live_server.url}{path}")
    page.evaluate("window.notReloaded = true")

    page.get_by_role("textbox", name="mail").fill("hedy")
    page.get_by_role("main").get_by_role("button", name=button).click()

    expect(page.get_by_text("Saisis une adresse mail valide.")).to_be_visible()
    assert page.evaluate("window.notReloaded")
    assert page.url == f"{live_server.url}{path}"

    page.get_by_role("textbox", name="mail").fill("hedy@example.com")
    page.get_by_role("main").get_by_role("button", name=button).click()

    expect(page.get_by_text("Merci, nous te préviendrons dès que")).to_be_visible()
    assert page.url == f"{live_server.url}{path}"
