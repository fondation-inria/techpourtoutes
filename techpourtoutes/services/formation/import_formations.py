import tempfile

from techpourtoutes.utils.onisep import read_onisep_csv, read_onisep_json

from ..base import BaseService
from ..onisep_api.fetch_formations import FetchOnisepFormations
from .upsert_formations import UpsertFormations


class ImportFormations(BaseService):
    """The dataset is downloaded to disk and read from there one record at a time, never held
    whole in memory."""

    SAMPLE = "formations_sample.csv"

    def perform(self, *, sample: bool = False) -> None:
        if sample:
            UpsertFormations(records=read_onisep_csv(self.SAMPLE))
        else:
            self._import_downloaded()

    def _import_downloaded(self):
        with tempfile.TemporaryFile() as dataset:
            result = FetchOnisepFormations(file=dataset)
            if result.failure:
                self.fail_with_errors(result)
            UpsertFormations(records=read_onisep_json(dataset))
