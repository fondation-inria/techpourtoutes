import gc
import json
import tempfile

import httpx

from techpourtoutes.services.carif_oref_api.fetch_formations import FetchCarifOrefFormations


def _page(formations, *, pages):
    return {"formations": formations, "pagination": {"nombre_de_page": pages}}


def _fetch():
    """The service, and the records it wrote down, one JSON document per line."""
    with tempfile.TemporaryFile("w+", encoding="utf-8") as file:
        result = FetchCarifOrefFormations(file=file)
        file.seek(0)
        return result, [json.loads(line) for line in file]


def test_every_page_announced_is_fetched_and_written_down(httpx_mock):
    httpx_mock.add_response(json=_page([{"intitule_rco": "un"}], pages=3))
    httpx_mock.add_response(json=_page([{"intitule_rco": "deux"}], pages=3))
    httpx_mock.add_response(json=_page([{"intitule_rco": "trois"}], pages=3))

    result, records = _fetch()

    assert result.success
    assert [record["intitule_rco"] for record in records] == ["un", "deux", "trois"]
    assert [request.url.params["page"] for request in httpx_mock.get_requests()] == ["1", "2", "3"]


def test_a_single_page_catalogue_is_not_asked_twice(httpx_mock):
    httpx_mock.add_response(json=_page([{"intitule_rco": "un"}], pages=1))

    _fetch()

    assert len(httpx_mock.get_requests()) == 1


def test_no_page_is_left_in_memory_once_written_down(httpx_mock):
    """httpx keeps every response in a reference cycle: left to the garbage collector, the 63
    pages of the catalogue piled up some 100 MB before it ran."""
    for _ in range(3):
        httpx_mock.add_response(json=_page([{"intitule_rco": "un"}], pages=3))
    gc.collect()
    gc.disable()
    try:
        _fetch()
        responses = [obj for obj in gc.get_objects() if isinstance(obj, httpx.Response)]
    finally:
        gc.enable()

    assert responses == []


def test_a_page_that_fails_stops_the_walk(httpx_mock):
    httpx_mock.add_response(json=_page([{"intitule_rco": "un"}], pages=3))
    httpx_mock.add_response(status_code=503)

    result, _records = _fetch()

    assert result.failure
    assert len(httpx_mock.get_requests()) == 2
