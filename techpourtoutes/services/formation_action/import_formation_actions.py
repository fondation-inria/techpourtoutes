import tempfile

from techpourtoutes.utils.onisep import read_onisep_csv, read_onisep_json

from ..base import BaseService
from ..onisep_api.fetch_formation_actions import FetchOnisepFormationActions
from .upsert_formation_actions import UpsertFormationActions


class ImportFormationActions(BaseService):
    """Feed the FormationAction table, from the committed samples or from the Onisep open data.
    Both ends must already be imported: an action whose formation or établissement is unknown
    is dropped by the upsert.

    Each dataset is downloaded to disk and read from there one record at a time, never held
    whole in memory: the lycée one alone weighs 70 MB."""

    SCOPES = ("lycee", "superieur")
    SAMPLE_PREFIX = "formation_actions"

    def perform(self, *, scope: str = "all", sample: bool = False) -> None:
        for single_scope in self._scopes_covered_by(scope):
            if sample:
                UpsertFormationActions(
                    records=self._sample_records(single_scope), scope=single_scope
                )
            else:
                self._import_downloaded(single_scope)

    def _scopes_covered_by(self, scope):
        return self.SCOPES if scope == "all" else (scope,)

    def _sample_records(self, scope):
        return read_onisep_csv(f"{self.SAMPLE_PREFIX}_{scope}_sample.csv")

    def _import_downloaded(self, scope):
        with tempfile.TemporaryFile() as dataset:
            result = FetchOnisepFormationActions(scope=scope, file=dataset)
            if result.failure:
                self.fail_with_errors(result)
            UpsertFormationActions(records=read_onisep_json(dataset), scope=scope)
