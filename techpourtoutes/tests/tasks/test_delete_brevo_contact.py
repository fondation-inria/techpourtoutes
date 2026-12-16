import uuid
from unittest.mock import MagicMock, patch

import pytest
from django.test import override_settings

from techpourtoutes.models import User
from techpourtoutes.tasks._retry import TransientError
from techpourtoutes.tasks.delete_brevo_contact import delete_brevo_contact_task

DELETED_ACCOUNT_PK = str(uuid.uuid4())


@pytest.mark.django_db
@override_settings(CELERY_TASK_ALWAYS_EAGER=True, BREVO_API_KEY="test")
def test_delete_brevo_contact_task_runs_service():
    with patch("techpourtoutes.tasks.delete_brevo_contact.DeleteBrevoContact") as mock_service:
        mock_service.return_value = MagicMock(success=True, failure=False, errors=[])

        delete_brevo_contact_task(DELETED_ACCOUNT_PK, [42])

        mock_service.assert_called_once_with(ext_id=DELETED_ACCOUNT_PK, list_ids=[42])


@pytest.mark.django_db
@pytest.mark.parametrize("change", [{"is_pro": False}, {"brevo_sync_enabled": False}])
@override_settings(CELERY_TASK_ALWAYS_EAGER=True, BREVO_API_KEY="test")
def test_delete_brevo_contact_task_runs_service_for_an_account_brevo_no_longer_holds(pro, change):
    User.all_objects.filter(pk=pro.pk).update(**change)

    with patch("techpourtoutes.tasks.delete_brevo_contact.DeleteBrevoContact") as mock_service:
        mock_service.return_value = MagicMock(success=True, failure=False, errors=[])

        delete_brevo_contact_task(str(pro.pk), [42])

        mock_service.assert_called_once_with(ext_id=str(pro.pk), list_ids=[42])


@pytest.mark.django_db
@override_settings(CELERY_TASK_ALWAYS_EAGER=True, BREVO_API_KEY="test")
def test_delete_brevo_contact_task_leaves_an_account_back_on_a_list(pro):
    with patch("techpourtoutes.tasks.delete_brevo_contact.DeleteBrevoContact") as mock_service:
        delete_brevo_contact_task(str(pro.pk), [42])

        mock_service.assert_not_called()


@pytest.mark.django_db
@override_settings(CELERY_TASK_ALWAYS_EAGER=True, BREVO_API_KEY="test")
def test_delete_brevo_contact_task_raises_runtime_error_on_permanent_failure():
    with patch("techpourtoutes.tasks.delete_brevo_contact.DeleteBrevoContact") as mock_service:
        mock_service.return_value = MagicMock(
            success=False, failure=True, errors=["nope"], failed_with_transient_error=False
        )

        with pytest.raises(RuntimeError, match="nope"):
            delete_brevo_contact_task(DELETED_ACCOUNT_PK, [42])


@pytest.mark.django_db
@override_settings(CELERY_TASK_ALWAYS_EAGER=True, BREVO_API_KEY="test")
def test_delete_brevo_contact_task_raises_transient_error_on_transient_failure():
    with patch("techpourtoutes.tasks.delete_brevo_contact.DeleteBrevoContact") as mock_service:
        mock_service.return_value = MagicMock(
            success=False, failure=True, errors=["nope"], failed_with_transient_error=True
        )

        with pytest.raises(TransientError, match="nope"):
            delete_brevo_contact_task(DELETED_ACCOUNT_PK, [42])
