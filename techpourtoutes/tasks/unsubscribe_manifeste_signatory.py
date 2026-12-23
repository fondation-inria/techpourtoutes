from celery import shared_task

from techpourtoutes.services.contact.unsubscribe_manifeste_signatory import (
    UnsubscribeManifesteSignatory,
)

from ._retry import RETRY_KWARGS, raise_failure


@shared_task(bind=True, **RETRY_KWARGS)
def unsubscribe_manifeste_signatory_task(self, email: str):
    result = UnsubscribeManifesteSignatory(email=email)
    if result.failure:
        raise_failure(result)
