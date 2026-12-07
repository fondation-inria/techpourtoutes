from playwright.sync_api import expect


def _open_testimonials(page, live_server):
    page.goto(f"{live_server.url}/trouver-une-mentore/")
    return page.get_by_role("region", name="Témoignages de mentors")


def test_the_carousel_goes_to_the_next_testimonial_and_back(page, live_server):
    carousel = _open_testimonials(page, live_server)
    previous = carousel.get_by_role("button", name="Témoignage précédent")
    expect(previous).to_have_attribute("aria-disabled", "true")

    carousel.get_by_role("button", name="Témoignage suivant").click()
    expect(carousel.get_by_text("Témoignage 2 sur 3")).to_be_attached()
    expect(previous).not_to_have_attribute("aria-disabled", "true")

    previous.click()
    expect(carousel.get_by_text("Témoignage 1 sur 3")).to_be_attached()
    expect(previous).to_have_attribute("aria-disabled", "true")


def test_the_carousel_stops_at_the_last_testimonial(page, live_server):
    carousel = _open_testimonials(page, live_server)
    next_button = carousel.get_by_role("button", name="Témoignage suivant")
    next_button.click()
    expect(carousel.get_by_text("Témoignage 2 sur 3")).to_be_attached()

    next_button.click()
    expect(carousel.get_by_text("Témoignage 3 sur 3")).to_be_attached()
    expect(next_button).to_have_attribute("aria-disabled", "true")
