import pytest
from django.contrib.sessions.middleware import SessionMiddleware
from django.core import mail
from django.test import RequestFactory

from techpourtoutes.utils.login_code import log_in_with_code, send_login_code


@pytest.fixture
def request_with_session():
    request = RequestFactory().post("/")
    SessionMiddleware(lambda request: None).process_request(request)
    return request


@pytest.mark.django_db
def test_send_login_code_mails_a_new_code_to_an_active_account(pro):
    send_login_code(pro.email)

    assert [message.to for message in mail.outbox] == [[pro.email]]


@pytest.mark.django_db
def test_send_login_code_mails_nothing_to_an_unknown_address():
    send_login_code("nobody@example.com")

    assert mail.outbox == []


@pytest.mark.django_db
def test_send_login_code_mails_nothing_to_an_inactive_account(inactive_user):
    send_login_code(inactive_user.email)

    assert mail.outbox == []


@pytest.mark.django_db
def test_log_in_with_code_logs_in_who_gives_her_code(request_with_session, pro):
    code = pro.issue_login_code()

    assert log_in_with_code(request_with_session, pro.email, code) == pro
    assert request_with_session.session["_auth_user_id"] == str(pro.pk)


@pytest.mark.django_db
@pytest.mark.parametrize("email", ["alice@example.com", "nobody@example.com"])
def test_log_in_with_code_refuses_a_wrong_code_or_an_unknown_address(
    request_with_session, pro, email
):
    pro.issue_login_code()

    assert log_in_with_code(request_with_session, email, "000000") is None
    assert "_auth_user_id" not in request_with_session.session


@pytest.mark.django_db
def test_log_in_with_code_refuses_an_inactive_account(request_with_session, inactive_user):
    code = inactive_user.issue_login_code()

    assert log_in_with_code(request_with_session, inactive_user.email, code) is None
