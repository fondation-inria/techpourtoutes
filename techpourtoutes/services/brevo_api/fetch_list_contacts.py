from .base_service import BrevoApiBaseService


class FetchBrevoListContacts(BrevoApiBaseService):
    """Every contact of a list, read one page after the other."""

    def perform(self, *, list_id: int) -> None:
        self.contacts = []
        while True:
            self.request(
                method="get_contacts_from_list", list_id=list_id, offset=len(self.contacts)
            )
            page = self.brevo_response_body
            self.contacts += page.contacts
            if not page.contacts or len(self.contacts) >= page.count:
                return
