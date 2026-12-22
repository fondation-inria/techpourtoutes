from unittest.mock import MagicMock, patch

import pytest

from techpourtoutes.tasks._retry import TransientError
from techpourtoutes.tasks.unsubscribe_manifeste_signatory import (
    unsubscribe_manifeste_signatory_task,
)

SERVICE = "techpourtoutes.tasks.unsubscribe_manifeste_signatory.UnsubscribeManifesteSignatory"


def test_unsubscribe_manifeste_signatory_task_runs_service():
    with patch(SERVICE) as service:
        service.return_value = MagicMock(failure=False)
        unsubscribe_manifeste_signatory_task("manon@example.com")

    service.assert_called_once_with(email="manon@example.com")


def test_unsubscribe_manifeste_signatory_task_raises_transient_error_on_transient_failure():
    with patch(SERVICE) as service:
        service.return_value = MagicMock(
            failure=True, errors=["down"], failed_with_transient_error=True
        )
        with pytest.raises(TransientError):
            unsubscribe_manifeste_signatory_task("manon@example.com")
