import httpx

from .base import BaseClient

# The Onisep open data platform serves whole datasets as a single file, without an API key.
BASE_URL = "https://data.onisep.fr/api/v1/downloads"
DOWNLOAD_TIMEOUT = 180


class OnisepClient(BaseClient):
    def __init__(self):
        super().__init__(base_url=BASE_URL)

    def download_dataset(self, *, dataset_id: str, file) -> httpx.Response:
        """Stream the dataset into `file`: the biggest weighs 70 MB, which parsed whole would take
        four times as much memory as the worker can spare."""
        url = f"{self.base_url}/{dataset_id}/{dataset_id}.json"
        with httpx.stream("GET", url, timeout=DOWNLOAD_TIMEOUT) as response:
            if response.is_success:
                for chunk in response.iter_bytes():
                    file.write(chunk)
        return response
