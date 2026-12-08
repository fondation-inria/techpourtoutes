import httpx
import ijson

from techpourtoutes.clients.onisep import OnisepClient
from techpourtoutes.services.base_api import BaseApiService

HTTP_ERROR_MESSAGE = "Le téléchargement du jeu de données Onisep a échoué (code {code})."
NETWORK_ERROR_MESSAGE = "Impossible de joindre l'open data Onisep."
PAYLOAD_ERROR_MESSAGE = "La réponse Onisep n'est pas un JSON exploitable."


class OnisepApiBaseService(BaseApiService):
    """Download a dataset into the `file` its caller hands over, and check it whole: the upsert
    reads it one record at a time and writes as it goes, so it must not start on a broken file.
    """

    def request(self, *, method: str, file, **kwargs) -> None:
        try:
            response = getattr(OnisepClient(), method)(file=file, **kwargs)
        except httpx.RequestError:
            self.network_error = True
            self.fail(NETWORK_ERROR_MESSAGE)
            return

        if not response.is_success:
            self.status_code = response.status_code
            self.fail(HTTP_ERROR_MESSAGE.format(code=response.status_code))
            return

        self._check_parses(file)

    def _check_parses(self, file) -> None:
        """A dataset is a list of records: anything else would read as an empty one."""
        file.seek(0)
        try:
            events = ijson.parse(file)
            if next(events) != ("", "start_array", None):
                self.fail(PAYLOAD_ERROR_MESSAGE)
            for _event in events:
                pass
        except ijson.JSONError:
            self.fail(PAYLOAD_ERROR_MESSAGE)
        file.seek(0)
