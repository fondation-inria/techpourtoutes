from .base_service import BrevoApiBaseService


class FetchBrevoContact(BrevoApiBaseService):
    """Exposes the `contact`, None when Brevo does not know her: no failure, she is just new."""

    def perform(self, *, identifier: str, identifier_type: str = "ext_id") -> None:
        self.request(method="get_contact", identifier=identifier, identifier_type=identifier_type)

    @property
    def contact(self):
        return self.brevo_response_body

    def _fail_with_errors(self, exc) -> None:
        if exc.status_code != 404:
            super()._fail_with_errors(exc)
