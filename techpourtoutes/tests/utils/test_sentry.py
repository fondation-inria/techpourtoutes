from django.urls import reverse

from techpourtoutes.utils.sentry import mask_url_token


def _event(path):
    return {"request": {"url": f"https://testserver{path}", "method": "GET"}}


def test_the_token_of_a_login_link_is_masked():
    event = mask_url_token(_event(reverse("login_verify", args=["secret"])), {})

    assert event["request"]["url"] == "https://testserver/se-connecter/token/[Filtered]/"


def test_the_token_of_a_legal_representative_is_masked():
    path = reverse("edit_legal_representative_authorization", args=["secret"])

    event = mask_url_token(_event(path), {})

    assert event["request"]["url"] == "https://testserver/autorisation/[Filtered]/signer/"


def test_a_url_without_token_is_kept():
    assert mask_url_token(_event("/"), {}) == _event("/")


def test_an_unknown_url_is_kept():
    assert mask_url_token(_event("/no-such-page/"), {}) == _event("/no-such-page/")


def test_an_event_without_request_is_kept():
    assert mask_url_token({"message": "import failed"}, {}) == {"message": "import failed"}
