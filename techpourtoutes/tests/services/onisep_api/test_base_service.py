import io

import httpx

from techpourtoutes.services.base import ErrorKind
from techpourtoutes.services.onisep_api.fetch_formations import FetchOnisepFormations

DATASET_URL = "https://data.onisep.fr/api/v1/downloads/5fa591127f501/5fa591127f501.json"


def test_a_successful_download_leaves_the_dataset_in_the_file_rewound(httpx_mock):
    httpx_mock.add_response(url=DATASET_URL, status_code=200, json=[{"code_nsf": "314"}])
    file = io.BytesIO()

    result = FetchOnisepFormations(file=file)

    assert result.success
    assert file.read() == b'[{"code_nsf":"314"}]'


def test_an_http_error_is_a_transient_failure(httpx_mock):
    httpx_mock.add_response(url=DATASET_URL, status_code=503)

    result = FetchOnisepFormations(file=io.BytesIO())

    assert result.failure
    assert "503" in result.errors[0]
    assert result.error_kind is ErrorKind.TRANSIENT


def test_a_network_error_is_a_transient_failure(httpx_mock):
    httpx_mock.add_exception(httpx.ConnectError("boom"))

    result = FetchOnisepFormations(file=io.BytesIO())

    assert result.failure
    assert result.error_kind is ErrorKind.TRANSIENT


def test_a_client_error_is_not_worth_retrying(httpx_mock):
    httpx_mock.add_response(url=DATASET_URL, status_code=404)

    result = FetchOnisepFormations(file=io.BytesIO())

    assert result.failure
    assert result.error_kind is ErrorKind.PERMANENT


def test_an_unparsable_body_fails(httpx_mock):
    httpx_mock.add_response(url=DATASET_URL, status_code=200, content=b"<html>oops</html>")

    result = FetchOnisepFormations(file=io.BytesIO())

    assert result.failure
    assert result.error_kind is ErrorKind.PERMANENT


def test_a_body_that_is_not_a_list_of_records_fails(httpx_mock):
    """Read as a dataset, it would hold no record: the import would pass for done."""
    httpx_mock.add_response(url=DATASET_URL, status_code=200, json={"error": "unavailable"})

    result = FetchOnisepFormations(file=io.BytesIO())

    assert result.failure
    assert result.error_kind is ErrorKind.PERMANENT


def test_a_truncated_body_fails(httpx_mock):
    """The upsert reads the file as it goes: it must not start on a dataset cut short."""
    httpx_mock.add_response(url=DATASET_URL, status_code=200, content=b'[{"code_nsf": "31')

    result = FetchOnisepFormations(file=io.BytesIO())

    assert result.failure
