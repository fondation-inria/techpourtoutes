from .base_service import BrevoApiBaseService


class UpsertBrevoContact(BrevoApiBaseService):
    def perform(self, *, ext_id: str | None = None, list_ids: list[int], attributes: dict) -> None:
        self.request(
            method="upsert_contact", ext_id=ext_id, list_ids=list_ids, attributes=attributes
        )
