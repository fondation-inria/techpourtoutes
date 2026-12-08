import io

from techpourtoutes.clients.onisep import OnisepClient

DATASET_URL = "https://data.onisep.fr/api/v1/downloads/5fa591127f501/5fa591127f501.json"


def test_onisep_client_downloads_a_dataset_into_a_file(httpx_mock):
    httpx_mock.add_response(url=DATASET_URL, status_code=200, json=[{"code_nsf": "314"}])
    file = io.BytesIO()

    response = OnisepClient().download_dataset(dataset_id="5fa591127f501", file=file)

    assert response.is_success
    assert file.getvalue() == b'[{"code_nsf":"314"}]'
    request = httpx_mock.get_request()
    assert request.method == "GET"
    assert str(request.url) == DATASET_URL


def test_onisep_client_writes_nothing_of_an_error_page(httpx_mock):
    httpx_mock.add_response(url=DATASET_URL, status_code=503, content=b"<html>Indisponible</html>")
    file = io.BytesIO()

    response = OnisepClient().download_dataset(dataset_id="5fa591127f501", file=file)

    assert response.status_code == 503
    assert file.getvalue() == b""
