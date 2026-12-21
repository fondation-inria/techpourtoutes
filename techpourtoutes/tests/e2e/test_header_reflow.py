from itertools import pairwise

import pytest
from django.urls import reverse
from playwright.sync_api import expect

DOUBLED_TEXT = "html { font-size: 200% !important; }"
SPILLING = """box => [...box.querySelectorAll('img, p')].filter(child => {
    const [inside, outside] = [child.getBoundingClientRect(), box.getBoundingClientRect()];
    return inside.top < outside.top || inside.bottom > outside.bottom || inside.right > innerWidth;
}).map(child => child.alt || child.textContent)"""


@pytest.mark.parametrize("width", [320, 375, 1280])
@pytest.mark.parametrize("home", ["program_home", "coalition_home"])
def test_the_header_and_the_banner_hold_their_content_once_the_text_is_doubled(
    page, live_server, home, width
):
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(f"{live_server.url}{reverse(home)}")
    page.add_style_tag(content=DOUBLED_TEXT)

    header = page.get_by_role("banner")
    banner = page.get_by_role("link", name="découvre")
    expect(banner).to_be_visible()
    assert header.evaluate(SPILLING) == []
    assert banner.evaluate(SPILLING) == []


@pytest.mark.parametrize("width", [320, 375, 1280])
@pytest.mark.parametrize("home", ["program_home", "coalition_home"])
def test_the_lines_of_a_title_stay_readable_once_the_text_is_doubled(
    page, live_server, home, width
):
    page.set_viewport_size({"width": width, "height": 900})
    page.goto(f"{live_server.url}{reverse(home)}")
    page.add_style_tag(content=DOUBLED_TEXT)

    title = page.locator("h1 span")
    padding = title.evaluate("title => parseFloat(getComputedStyle(title).paddingBottom)")
    lines = title.evaluate(
        "title => [...title.getClientRects()].map(line => [line.top, line.bottom])"
    )
    assert all(below[0] >= above[1] - padding for above, below in pairwise(lines))

    tagline = page.get_by_role("heading", name="Le futur sera").locator("span")
    assert tagline.evaluate_all(
        "lines => lines.every(l => l.clientHeight > parseFloat(getComputedStyle(l).fontSize))"
    )


@pytest.mark.parametrize(
    "url_name",
    ["new_mentor", "new_mentoree", "index_job_postings", "new_training_ambassador_beneficiary"],
)
def test_the_page_fits_the_window_once_the_text_is_doubled(page, live_server, url_name):
    page.set_viewport_size({"width": 1280, "height": 900})
    page.goto(f"{live_server.url}{reverse(url_name)}")
    page.add_style_tag(content=DOUBLED_TEXT)

    for block in (page.locator("main > div").first, page.locator("h1 span")):
        assert block.evaluate("block => block.getBoundingClientRect().right <= innerWidth")
