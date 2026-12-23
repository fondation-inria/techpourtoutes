import pytest
from django.urls import reverse
from playwright.sync_api import expect

from techpourtoutes.models import ManifesteSignature


@pytest.mark.parametrize("width", [390, 1440])
def test_signing_shows_the_errors_without_reloading_the_page_then_thanks_her(
    browser, live_server, width
):
    context = browser.new_context(viewport={"width": width, "height": 900})
    page = context.new_page()
    page.goto(f"{live_server.url}{reverse('new_manifeste_signature')}")
    url = page.url
    page.evaluate("window.notReloaded = true")

    page.get_by_label("Votre prénom*").filter(visible=True).fill("Manon")
    page.get_by_role("button", name="Je signe le manifeste").click()

    error = page.get_by_text("Vous devez accepter la politique").filter(visible=True)
    expect(error).to_have_count(1)
    expect(page.get_by_label("Votre prénom*").filter(visible=True)).to_have_value("Manon")
    assert page.evaluate("window.notReloaded")
    assert page.url == url

    page.get_by_label("Votre nom*").filter(visible=True).fill("Desbordes")
    page.get_by_label("Votre adresse mail*").filter(visible=True).fill("manon@example.com")
    page.get_by_label("Votre organisation*").filter(visible=True).fill("Latitudes")
    page.get_by_text("J'accepte la").filter(visible=True).click(position={"x": 5, "y": 5})
    page.get_by_role("button", name="Je signe le manifeste").click()

    expect(page.get_by_role("heading", name="Merci pour votre signature")).to_be_visible()
    assert ManifesteSignature.objects.get().email == "manon@example.com"
    context.close()
