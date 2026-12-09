import gc
import json

from .base_service import CarifOrefApiBaseService


class FetchCarifOrefFormations(CarifOrefApiBaseService):
    """Every page, written to `file` one JSON record per line as each page comes, so that memory
    never holds more than a page."""

    PAGE_SIZE = 1000

    def perform(self, *, file) -> None:
        page = 1
        while True:
            payload = self.request(method="fetch_formations", page=page, limit=self.PAGE_SIZE)
            for record in payload["formations"]:
                file.write(json.dumps(record) + "\n")
            # httpx keeps each response in a reference cycle, body included: left to the
            # garbage collector, the pages pile up faster than it frees them.
            gc.collect()
            if page >= payload["pagination"]["nombre_de_page"]:
                return
            page += 1
