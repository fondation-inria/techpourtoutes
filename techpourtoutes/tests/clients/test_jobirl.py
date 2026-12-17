from django.test import override_settings

from techpourtoutes.clients.jobirl import JobirlClient

JOBIRL_URL = "https://jobirl.example.test"


@override_settings(JOBIRL_URL=JOBIRL_URL, JOBIRL_API_KEY="secret")
def test_jobirl_client_identifies_as_techpourtoutes(httpx_mock):
    # Jobirl's server answers 403 to the user agents of curl, requests and httpx.
    httpx_mock.add_response(url=f"{JOBIRL_URL}/techpourtoutes/api/user_register")

    JobirlClient().post(path="user_register", data={})

    request = httpx_mock.get_request()
    assert request.headers["User-Agent"] == "TechPourToutes"
    assert request.headers["Authorization"] == "Bearer Bearer: secret"
