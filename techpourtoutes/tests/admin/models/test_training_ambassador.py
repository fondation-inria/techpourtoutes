import re
from datetime import UTC, date, datetime
from unittest.mock import MagicMock, patch

import pytest
from django.contrib import admin
from django.core import mail
from django.urls import reverse

from techpourtoutes.admin.models.training_ambassador import TrainingAmbassadorAdmin
from techpourtoutes.models import TrainingAmbassador, TrainingExperience, User

pytestmark = pytest.mark.django_db

CHANGELIST = "admin:techpourtoutes_trainingambassador_changelist"

Status = User.TrainingAmbassadorStatus


@pytest.fixture
def candidate(training_ambassador):
    training_ambassador.training_ambassador_status = Status.PENDING
    training_ambassador.save()
    return training_ambassador


def _change_url(ambassador):
    return reverse("admin:techpourtoutes_trainingambassador_change", args=[ambassador.pk])


def _status(ambassador):
    return User.objects.get(pk=ambassador.pk).training_ambassador_status


_NO_TRAINING = {
    "training_experiences-TOTAL_FORMS": "0",
    "training_experiences-INITIAL_FORMS": "0",
}


def _superuser_change(ambassador, **data):
    return {
        "civility": "Madame",
        "first_name": ambassador.first_name,
        "last_name": ambassador.last_name,
        "phone": "",
        "postal_code": "",
        "birth_date": "",
        "is_active": "on",
        **_NO_TRAINING,
        **data,
    }


def test_admin_training_ambassador_lists_the_ambassadors_only(
    verified_admin_client, training_ambassador, beneficiary
):
    content = verified_admin_client.get(reverse(CHANGELIST)).content.decode()

    assert "lina@example.com" in content
    assert "jade@example.com" not in content


def test_admin_training_ambassador_shows_her_school_and_her_training(
    verified_admin_client, training_ambassador, higher_ed_school, higher_ed_formation
):
    TrainingExperience.objects.create(
        user=training_ambassador,
        school=higher_ed_school,
        formation=higher_ed_formation,
        start_date=date(2025, 9, 1),
        end_date=date(2026, 8, 31),
    )
    url = reverse("admin:techpourtoutes_trainingambassador_change", args=[training_ambassador.pk])

    content = verified_admin_client.get(url).content.decode()

    assert "Université Paris-Saclay" in content
    assert "Master Informatique" in content


def test_admin_training_ambassador_creates_a_passwordless_ambassador_with_her_birth_date(
    verified_admin_client,
):
    response = verified_admin_client.post(
        reverse("admin:techpourtoutes_trainingambassador_add"),
        {
            "civility": "Madame",
            "first_name": "Zoé",
            "last_name": "Roux",
            "email": "zoe@example.com",
            "birth_date": "2004-05-02",
            "is_active": "on",
            "training_experiences-TOTAL_FORMS": "0",
            "training_experiences-INITIAL_FORMS": "0",
        },
    )

    assert response.status_code == 302
    ambassador = TrainingAmbassador.objects.get(email="zoe@example.com")
    assert not ambassador.is_pro
    assert not ambassador.has_usable_password()
    assert ambassador.birth_date == date(2004, 5, 2)


def _button(content, name):
    return re.search(rf'<button type="submit" name="{name}"[^>]*>', content)


def test_the_team_decides_on_a_pending_request_by_its_buttons(
    verified_training_ambassador_team_client, candidate
):
    content = verified_training_ambassador_team_client.get(_change_url(candidate)).content.decode()

    assert "Ambassadorat étudiant" in content
    assert "Demande d&#x27;ambassadorat" in content
    assert "En attente" in content
    assert 'name="training_ambassador_status"' not in content
    assert re.search(r'<button type="submit" name="_approve"[^>]*>\s*Valider', content)
    assert re.search(r'<button type="submit" name="_reject"[^>]*>\s*Refuser', content)
    assert not _button(content, "_set_pending")


@pytest.mark.parametrize(
    "status, label", [(Status.APPROVED, "Validée"), (Status.REJECTED, "Refusée")]
)
def test_the_team_only_reads_the_status_once_decided(
    verified_training_ambassador_team_client, candidate, status, label
):
    candidate.training_ambassador_status = status
    candidate.save()

    content = verified_training_ambassador_team_client.get(_change_url(candidate)).content.decode()

    assert label in content
    assert not _button(content, "_approve")
    assert not _button(content, "_reject")
    assert 'name="training_ambassador_status"' not in content


def test_the_team_decides_a_request_once(verified_training_ambassador_team_client, candidate):
    candidate.training_ambassador_status = Status.REJECTED
    candidate.save()

    verified_training_ambassador_team_client.post(
        _change_url(candidate), {"_approve": "1", **_NO_TRAINING}
    )

    assert _status(candidate) == Status.REJECTED
    assert mail.outbox == []


def test_a_superuser_may_set_any_status_whatever_the_current_one(
    verified_admin_client, training_ambassador
):
    content = verified_admin_client.get(_change_url(training_ambassador)).content.decode()

    assert re.search(r'name="_set_pending"[^>]*>\s*Remettre en attente', content)
    assert re.search(r'name="_reject"[^>]*>\s*Refuser', content)
    assert "disabled" in _button(content, "_approve").group(0)
    assert "disabled" not in _button(content, "_reject").group(0)


@pytest.mark.parametrize("button", ["_set_pending", "_reject"])
def test_a_superuser_is_warned_that_losing_her_approval_removes_her_from_discord(
    verified_admin_client, training_ambassador, button
):
    training_ambassador.discord_user_id = 1234
    training_ambassador.save()

    content = verified_admin_client.get(_change_url(training_ambassador)).content.decode()

    assert "retirée du serveur Discord" in _button(content, button).group(0)


def test_a_superuser_is_not_warned_about_discord_for_an_ambassador_who_never_joined(
    verified_admin_client, training_ambassador
):
    content = verified_admin_client.get(_change_url(training_ambassador)).content.decode()

    assert "Discord" not in _button(content, "_reject").group(0)


@pytest.mark.parametrize(
    "button, status, subject, said",
    [
        ("_approve", Status.APPROVED, "Vous êtes désormais ambassadrice étudiante", "validée"),
        (
            "_reject",
            Status.REJECTED,
            "Votre demande pour devenir ambassadrice étudiante",
            "refusée",
        ),
    ],
)
def test_admin_training_ambassador_decision_saves_the_form_and_is_mailed_to_her(
    verified_admin_client, candidate, button, status, subject, said
):
    response = verified_admin_client.post(
        _change_url(candidate),
        _superuser_change(candidate, first_name="Linda", **{button: "1"}),
        follow=True,
    )

    candidate = User.objects.get(pk=candidate.pk)
    assert candidate.training_ambassador_status == status
    assert candidate.first_name == "Linda"
    assert [message.subject for message in mail.outbox] == [subject]
    assert f"La demande de Linda BERNARD a été {said}." in response.content.decode()


def test_a_superuser_putting_a_request_back_to_pending_tells_her_nothing(
    verified_admin_client, training_ambassador
):
    response = verified_admin_client.post(
        _change_url(training_ambassador),
        _superuser_change(training_ambassador, _set_pending="1"),
        follow=True,
    )

    assert _status(training_ambassador) == Status.PENDING
    assert mail.outbox == []
    assert "La demande de Lina BERNARD a été remise en attente." in response.content.decode()


def test_a_superuser_may_reject_an_approved_ambassador(verified_admin_client, training_ambassador):
    verified_admin_client.post(
        _change_url(training_ambassador), _superuser_change(training_ambassador, _reject="1")
    )

    assert _status(training_ambassador) == Status.REJECTED
    assert [message.subject for message in mail.outbox] == [
        "Votre demande pour devenir ambassadrice étudiante"
    ]


def test_a_superuser_setting_the_current_status_again_tells_her_nothing(
    verified_admin_client, training_ambassador
):
    verified_admin_client.post(
        _change_url(training_ambassador), _superuser_change(training_ambassador, _approve="1")
    )

    assert _status(training_ambassador) == Status.APPROVED
    assert mail.outbox == []


def test_admin_training_ambassador_plain_save_decides_nothing(verified_admin_client, candidate):
    verified_admin_client.post(_change_url(candidate), _superuser_change(candidate))

    assert _status(candidate) == Status.PENDING
    assert mail.outbox == []


# ------------------- from the list -------------------


def _decide_url(ambassador, decision):
    return reverse(
        "admin:techpourtoutes_trainingambassador_decide", args=[ambassador.pk, decision]
    )


def test_the_list_offers_to_decide_on_a_pending_request_only(
    verified_training_ambassador_team_client, candidate, beneficiary
):
    beneficiary.is_training_ambassador = True
    beneficiary.training_ambassador_status = Status.APPROVED
    beneficiary.save()

    content = verified_training_ambassador_team_client.get(reverse(CHANGELIST)).content.decode()

    assert f'formaction="{_decide_url(candidate, "approve")}"' in content
    assert f'formaction="{_decide_url(candidate, "reject")}"' in content
    assert _decide_url(beneficiary, "approve") not in content


@pytest.mark.parametrize(
    "decision, status, subject",
    [
        ("approve", Status.APPROVED, "Vous êtes désormais ambassadrice étudiante"),
        ("reject", Status.REJECTED, "Votre demande pour devenir ambassadrice étudiante"),
    ],
)
def test_a_decision_from_the_list_is_mailed_to_her_and_comes_back_to_the_list(
    verified_training_ambassador_team_client, candidate, decision, status, subject
):
    response = verified_training_ambassador_team_client.post(_decide_url(candidate, decision))

    assert response.status_code == 302
    assert response["Location"] == reverse(CHANGELIST)
    assert _status(candidate) == status
    assert [message.subject for message in mail.outbox] == [subject]


def test_a_decision_from_the_list_comes_back_to_the_filtered_list(
    verified_training_ambassador_team_client, candidate
):
    filtered = f"{reverse(CHANGELIST)}?training_ambassador_status__exact=pending"

    response = verified_training_ambassador_team_client.post(
        _decide_url(candidate, "approve"), HTTP_REFERER=f"http://testserver{filtered}"
    )

    assert response["Location"] == f"http://testserver{filtered}"


def test_a_decided_request_is_not_decided_again_from_the_list(
    verified_training_ambassador_team_client, training_ambassador
):
    verified_training_ambassador_team_client.post(_decide_url(training_ambassador, "reject"))

    assert _status(training_ambassador) == Status.APPROVED
    assert mail.outbox == []


def test_deciding_from_the_list_takes_a_post(verified_training_ambassador_team_client, candidate):
    response = verified_training_ambassador_team_client.get(_decide_url(candidate, "approve"))

    assert response.status_code == 405
    assert _status(candidate) == Status.PENDING


def test_another_team_may_not_decide_from_the_list(verified_moderator_client, candidate, settings):
    settings.COALITION_TRAINING_AMBASSADOR_RECIPIENTS = ["training@example.com"]

    response = verified_moderator_client.post(_decide_url(candidate, "approve"))

    assert response.status_code == 403
    assert _status(candidate) == Status.PENDING


def test_admin_training_ambassador_lists_the_requests_by_status(verified_admin_client, candidate):
    content = verified_admin_client.get(
        reverse(CHANGELIST), {"training_ambassador_status__exact": Status.PENDING}
    ).content.decode()

    assert "lina@example.com" in content
    assert "En attente" in content


def test_the_training_ambassador_team_decides_on_a_request_and_nothing_else(
    verified_training_ambassador_team_client, candidate
):
    client = verified_training_ambassador_team_client

    response = client.post(
        _change_url(candidate), {"_approve": "1", "first_name": "Zoé", **_NO_TRAINING}
    )

    assert response.status_code == 302
    candidate = User.objects.get(pk=candidate.pk)
    assert candidate.training_ambassador_status == Status.APPROVED
    assert candidate.first_name == "Lina"
    assert len(mail.outbox) == 1


def test_the_training_ambassador_team_sees_her_school_and_her_training(
    verified_training_ambassador_team_client, candidate, higher_ed_school, higher_ed_formation
):
    TrainingExperience.objects.create(
        user=candidate,
        school=higher_ed_school,
        formation=higher_ed_formation,
        start_date=date(2025, 9, 1),
        end_date=date(2026, 8, 31),
    )

    content = verified_training_ambassador_team_client.get(_change_url(candidate)).content.decode()

    assert "Université Paris-Saclay" in content
    assert "Master Informatique" in content


def test_the_training_ambassador_team_may_neither_add_nor_delete_an_ambassador(
    verified_training_ambassador_team_client, candidate
):
    client = verified_training_ambassador_team_client
    delete_url = reverse("admin:techpourtoutes_trainingambassador_delete", args=[candidate.pk])

    assert client.get(reverse("admin:techpourtoutes_trainingambassador_add")).status_code == 403
    assert client.get(delete_url).status_code == 403


def test_a_chargee_de_mission_of_another_team_has_no_access_to_the_ambassadors(
    verified_moderator_client, candidate, settings
):
    settings.COALITION_TRAINING_AMBASSADOR_RECIPIENTS = ["training@example.com"]

    assert verified_moderator_client.get(reverse(CHANGELIST)).status_code == 403
    assert verified_moderator_client.get(_change_url(candidate)).status_code == 403


# ------------------- decided meanwhile -------------------


@pytest.fixture
def decided_meanwhile(candidate):
    """She is loaded pending, as on a page opened before another member of the team approved
    her request."""
    stale = User.objects.get(pk=candidate.pk)
    User.objects.filter(pk=candidate.pk).update(training_ambassador_status=Status.APPROVED)
    with patch.object(TrainingAmbassadorAdmin, "get_object", return_value=stale):
        yield candidate


def test_a_decision_from_her_page_loses_to_one_taken_meanwhile(
    verified_training_ambassador_team_client, decided_meanwhile
):
    response = verified_training_ambassador_team_client.post(
        _change_url(decided_meanwhile), {"_reject": "1", **_NO_TRAINING}, follow=True
    )

    assert _status(decided_meanwhile) == Status.APPROVED
    assert mail.outbox == []
    assert "Cette demande a été validée entre-temps." in response.content.decode()


def test_a_decision_from_the_list_loses_to_one_taken_meanwhile(
    verified_training_ambassador_team_client, decided_meanwhile
):
    response = verified_training_ambassador_team_client.post(
        _decide_url(decided_meanwhile, "reject"), follow=True
    )

    assert _status(decided_meanwhile) == Status.APPROVED
    assert mail.outbox == []
    assert "Cette demande a été validée entre-temps." in response.content.decode()


def test_a_plain_save_of_her_page_keeps_a_decision_taken_meanwhile(
    verified_admin_client, decided_meanwhile
):
    verified_admin_client.post(
        _change_url(decided_meanwhile), _superuser_change(decided_meanwhile)
    )

    assert _status(decided_meanwhile) == Status.APPROVED


def test_a_plain_save_of_her_page_keeps_a_discord_account_linked_meanwhile(
    verified_admin_client, candidate
):
    stale = User.objects.get(pk=candidate.pk)
    User.objects.filter(pk=candidate.pk).update(discord_user_id=123456789)
    with patch.object(TrainingAmbassadorAdmin, "get_object", return_value=stale):
        verified_admin_client.post(_change_url(candidate), _superuser_change(candidate))

    assert User.objects.get(pk=candidate.pk).discord_user_id == 123456789


# ------------------- Discord -------------------

REMOVAL_TASK = "techpourtoutes.admin.models.user.remove_discord_guild_member_task"


def test_her_page_shows_when_she_acknowledged_discord_is_independent(
    verified_admin_client, training_ambassador
):
    training_ambassador.discord_terms_accepted_at = datetime(2026, 12, 1, 10, 30, tzinfo=UTC)
    training_ambassador.save()

    content = verified_admin_client.get(_change_url(training_ambassador)).content.decode()

    assert "A reconnu que Discord est indépendant de TechPourToutes le" in content
    assert "1 décembre 2026" in content
    assert 'name="discord_terms_accepted_at"' not in content


def test_a_superuser_is_warned_that_deactivating_her_removes_her_from_discord(
    verified_admin_client, training_ambassador
):
    training_ambassador.discord_user_id = 1234
    training_ambassador.save()

    content = verified_admin_client.get(_change_url(training_ambassador)).content.decode()

    assert "retiré du serveur Discord" in content


def test_a_superuser_is_not_warned_about_discord_when_deactivating_one_who_never_joined(
    verified_admin_client, training_ambassador
):
    content = verified_admin_client.get(_change_url(training_ambassador)).content.decode()

    assert "retiré du serveur Discord" not in content


def test_deactivating_her_removes_her_from_the_discord_server(
    verified_admin_client, training_ambassador, django_capture_on_commit_callbacks
):
    training_ambassador.discord_user_id = 1234
    training_ambassador.save()
    data = _superuser_change(training_ambassador)
    del data["is_active"]

    with patch(REMOVAL_TASK) as task, django_capture_on_commit_callbacks(execute=True):
        verified_admin_client.post(_change_url(training_ambassador), data)

    task.delay.assert_called_once_with(1234)
    ambassador = User.all_objects.get(pk=training_ambassador.pk)
    assert not ambassador.is_active
    assert ambassador.discord_user_id is None


def test_saving_her_still_active_keeps_her_on_the_discord_server(
    verified_admin_client, training_ambassador, django_capture_on_commit_callbacks
):
    training_ambassador.discord_user_id = 1234
    training_ambassador.save()

    with patch(REMOVAL_TASK) as task, django_capture_on_commit_callbacks(execute=True):
        verified_admin_client.post(
            _change_url(training_ambassador), _superuser_change(training_ambassador)
        )

    task.delay.assert_not_called()
    assert User.objects.get(pk=training_ambassador.pk).discord_user_id == 1234


def test_deactivating_her_while_rejecting_her_removes_her_from_discord_once(
    verified_admin_client, training_ambassador, django_capture_on_commit_callbacks
):
    training_ambassador.discord_user_id = 1234
    training_ambassador.save()
    data = _superuser_change(training_ambassador, _reject="1")
    del data["is_active"]

    with (
        patch(REMOVAL_TASK) as task,
        patch(
            "techpourtoutes.services.training_ambassador.moderate_training_ambassador"
            ".remove_discord_guild_member_task"
        ) as moderation_task,
        django_capture_on_commit_callbacks(execute=True),
    ):
        verified_admin_client.post(_change_url(training_ambassador), data)

    task.delay.assert_called_once_with(1234)
    moderation_task.delay.assert_not_called()
    ambassador = User.all_objects.get(pk=training_ambassador.pk)
    assert ambassador.training_ambassador_status == Status.REJECTED


def test_deleting_her_removes_her_from_the_discord_server(
    verified_admin_client, training_ambassador, django_capture_on_commit_callbacks
):
    training_ambassador.discord_user_id = 1234
    training_ambassador.save()
    url = reverse("admin:techpourtoutes_trainingambassador_delete", args=[training_ambassador.pk])

    with patch(REMOVAL_TASK) as task, django_capture_on_commit_callbacks(execute=True):
        verified_admin_client.post(url, {"post": "yes"})

    task.delay.assert_called_once_with(1234)
    assert not User.all_objects.filter(pk=training_ambassador.pk).exists()


def test_deleting_ambassadors_from_the_list_removes_them_from_the_discord_server(
    verified_admin_client, training_ambassador, django_capture_on_commit_callbacks
):
    training_ambassador.discord_user_id = 1234
    training_ambassador.save()

    with patch(REMOVAL_TASK) as task, django_capture_on_commit_callbacks(execute=True):
        verified_admin_client.post(
            reverse(CHANGELIST),
            {
                "action": "delete_selected",
                "_selected_action": [str(training_ambassador.pk)],
                "post": "yes",
            },
        )

    task.delay.assert_called_once_with(1234)
    assert not User.all_objects.filter(pk=training_ambassador.pk).exists()


def test_deactivating_her_removes_the_discord_account_she_linked_while_her_page_was_open(
    rf, training_ambassador, django_capture_on_commit_callbacks
):
    seen = TrainingAmbassador.objects.get(pk=training_ambassador.pk)
    seen.is_active = False
    User.objects.filter(pk=training_ambassador.pk).update(discord_user_id=1234)
    form = MagicMock(**{"save.return_value": seen})

    with patch(REMOVAL_TASK) as task, django_capture_on_commit_callbacks(execute=True):
        TrainingAmbassadorAdmin(TrainingAmbassador, admin.site).save_form(rf.post("/"), form, True)

    task.delay.assert_called_once_with(1234)
    assert seen.discord_user_id is None
