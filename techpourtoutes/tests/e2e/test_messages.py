import pytest
from django.urls import reverse
from playwright.sync_api import expect

from techpourtoutes.models import Event

SAVED = "Événement enregistré"


@pytest.fixture
def saved_message(page, live_server, beneficiary, event):
    event.status = Event.Status.APPROVED
    event.save()
    page.goto(f"{live_server.url}/se-connecter/token/{beneficiary.issue_login_token()}/")
    page.goto(f"{live_server.url}{reverse('index_events')}")
    page.evaluate("document.querySelector('[role=status]').dataset.sameRegion = 'yes'")
    page.clock.install()
    page.get_by_role("button", name="Enregistrer cet événement").click()
    message = page.get_by_role("status").get_by_text(SAVED)
    expect(message).to_be_visible()
    return message


def test_a_success_lands_in_the_status_region_the_page_already_had(page, saved_message):
    expect(page.locator("[role=status][data-same-region=yes]")).to_contain_text(SAVED)
    expect(page.get_by_role("alert").filter(has_text=SAVED)).to_have_count(0)


def test_a_success_leaves_after_ten_seconds(page, saved_message):
    page.mouse.move(0, 0)

    page.clock.run_for(9_000)
    expect(saved_message).to_be_visible()
    page.clock.run_for(2_000)
    expect(saved_message).to_be_hidden()


def test_a_success_stays_under_the_mouse(page, saved_message):
    saved_message.hover()
    page.clock.run_for(30_000)
    expect(saved_message).to_be_visible()

    page.mouse.move(0, 0)
    page.clock.run_for(11_000)
    expect(saved_message).to_be_hidden()


def test_a_success_stays_while_its_close_button_has_the_focus(page, saved_message):
    page.get_by_role("status").get_by_role("button", name="Fermer").focus()
    page.clock.run_for(30_000)

    expect(saved_message).to_be_visible()
