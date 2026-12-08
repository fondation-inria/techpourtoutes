import json
import tempfile

from ..base import BaseService
from ..carif_oref_api.fetch_formations import FetchCarifOrefFormations
from .upsert_carif_oref_formations import UpsertCarifOrefFormations


class ImportCarifOrefFormations(BaseService):
    """Feed the apprenticeship formations from the Carif-Oref catalogue.

    Unlike the Onisep imports there is no committed sample to fall back on: the catalogue is
    only ever read over the network. The pages are written to disk as they come, then read from
    there one record at a time, never all held in memory. Nothing is written unless every page
    came back.
    """

    def perform(self) -> None:
        with tempfile.TemporaryFile("w+", encoding="utf-8") as file:
            self._download(file)
            UpsertCarifOrefFormations(records=map(json.loads, file))

    def _download(self, file) -> None:
        result = FetchCarifOrefFormations(file=file)
        if result.failure:
            self.fail_with_errors(result)
        file.seek(0)
