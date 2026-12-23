import pytest
from django.urls import reverse
from playwright.sync_api import expect

TEXT_SPACING = """* {
    line-height: 1.5 !important;
    letter-spacing: 0.12em !important;
    word-spacing: 0.16em !important;
}
p { margin-bottom: 2em !important; }"""
DOUBLED_TEXT = "html { font-size: 200% !important; }"
OVERFLOWING = """cards => cards.filter(card => [...card.querySelectorAll('*')].some(child => {
    if (child.closest('.sr-only')) return false;
    const [inside, outside] = [child.getBoundingClientRect(), card.getBoundingClientRect()];
    return inside.bottom > outside.bottom + 1 || inside.right > outside.right + 1;
})).map(card => card.textContent.trim().split('\\n')[0])"""
TOO_WIDE = """texts => texts.filter(text => text.clientWidth && (
    text.scrollWidth > text.clientWidth + 1 || text.getBoundingClientRect().right > innerWidth
)).map(text => text.textContent.trim())"""


@pytest.mark.parametrize("width", [320, 375, 800])
@pytest.mark.parametrize("style", ["", TEXT_SPACING])
@pytest.mark.parametrize("account", ["pro", "beneficiary"])
def test_the_account_cards_hold_their_content(page, live_server, request, account, style, width):
    user = request.getfixturevalue(account)
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(f"{live_server.url}/se-connecter/token/{user.issue_login_token()}/")
    page.goto(f"{live_server.url}{reverse('show_account')}")
    if style:
        page.add_style_tag(content=style)

    cards = page.get_by_role("main").locator(".shadow-box")
    expect(cards.first).to_be_visible()
    assert cards.evaluate_all(OVERFLOWING) == []


def test_the_account_cards_of_a_row_are_as_tall_as_each_other(page, live_server, pro):
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(f"{live_server.url}/se-connecter/token/{pro.issue_login_token()}/")
    page.goto(f"{live_server.url}{reverse('show_account')}")

    boxes = [card.bounding_box() for card in page.locator("main .shadow-box").all()]
    rows = {}
    for box in boxes:
        rows.setdefault(round(box["y"]), set()).add(round(box["height"]))
    assert len(rows) < len(boxes)
    assert all(len(heights) == 1 for heights in rows.values())


@pytest.mark.parametrize("width", [375, 1280])
def test_the_workshop_cards_hold_their_content_once_the_text_is_doubled(page, live_server, width):
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(f"{live_server.url}{reverse('new_workshop_request')}")
    page.add_style_tag(content=DOUBLED_TEXT)

    cards = page.get_by_role("listitem").filter(has=page.get_by_role("heading", level=3))
    expect(cards).to_have_count(4)
    assert cards.evaluate_all(OVERFLOWING) == []


@pytest.mark.parametrize("width", [320, 375, 768, 1280])
@pytest.mark.parametrize("style", ["", TEXT_SPACING, DOUBLED_TEXT])
def test_the_texts_of_the_coalition_home_fit_their_cards(page, live_server, style, width):
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(f"{live_server.url}{reverse('coalition_home')}")
    if style:
        page.add_style_tag(content=style)

    cards = page.get_by_role("main").locator(".bg-black, .shadow-black")
    texts = cards.locator("h2, h3, p, blockquote, p > span")
    expect(texts.get_by_text("30 %")).to_be_visible()
    assert texts.evaluate_all(TOO_WIDE) == []
