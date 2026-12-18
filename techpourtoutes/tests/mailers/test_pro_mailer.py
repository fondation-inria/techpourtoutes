import pytest
from django.core import mail

from techpourtoutes.mailers import ProMailer
from techpourtoutes.models import Event, Pro
from techpourtoutes.utils.time_zones import TimeZone


@pytest.mark.django_db
def test_welcome_sends_email_to_pro(pro):
    ProMailer.welcome(pro=pro, code="123456")

    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert message.to == [pro.email]
    assert "Bienvenue" in message.subject
    assert pro.first_name in message.body


@pytest.mark.django_db
def test_welcome_gives_the_login_code(pro):
    ProMailer.welcome(pro=pro, code="123456")

    message = mail.outbox[0]
    assert "123456" in message.body
    assert "123456" in message.alternatives[0][0]


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("engagements", "expected", "unexpected"),
    [
        ([Pro.Engagement.WORK_AMBASSADOR], "prendre la parole", "48 heures"),
        (
            [Pro.Engagement.WORK_AMBASSADOR, Pro.Engagement.MENTOR],
            "48 heures",
            "prendre la parole",
        ),
    ],
)
def test_welcome_tells_a_work_ambassador_alone_how_she_will_be_contacted(
    pro, engagements, expected, unexpected
):
    pro.engagements = engagements

    ProMailer.welcome(pro=pro, code="123456")

    message = mail.outbox[0]
    for content in (message.body, message.alternatives[0][0]):
        assert expected in content
        assert unexpected not in content


@pytest.mark.django_db
def test_engagement_added_sends_email_to_pro(pro):
    ProMailer.engagement_added(pro=pro)

    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert message.to == [pro.email]
    assert "Votre nouvelle demande d'engagement" in message.subject
    assert pro.first_name in message.body


@pytest.mark.django_db
def test_welcome_attaches_its_brevo_tags(pro):
    ProMailer.welcome(pro=pro, code="123456")

    assert mail.outbox[0].tags == ["utilisateur", "coalition", "mail de bienvenue"]


@pytest.mark.django_db
def test_event_submitted_confirms_the_event_is_awaiting_validation(event):
    ProMailer.event_submitted(event=event)

    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert message.to == [event.created_by.email]
    assert "en cours de validation" in message.subject
    assert event.title in message.body
    assert message.tags == ["utilisateur", "coalition", "événement soumis"]


@pytest.mark.django_db
@pytest.mark.parametrize("send", [ProMailer.event_submitted, ProMailer.event_updated])
def test_event_mails_name_the_time_zone_of_an_event_away_from_paris(event, send):
    event.time_zone = TimeZone.REUNION

    send(event=event)

    message = mail.outbox[0]
    for content in (message.body, message.alternatives[0][0]):
        assert "18h00 (heure de La Réunion)" in content


@pytest.mark.django_db
@pytest.mark.parametrize("send", [ProMailer.event_submitted, ProMailer.event_updated])
def test_event_mails_never_name_paris_time(event, send):
    send(event=event)

    message = mail.outbox[0]
    for content in (message.body, message.alternatives[0][0]):
        assert "heure de" not in content


@pytest.mark.django_db
def test_event_approved_notifies_its_author(event):
    ProMailer.event_approved(event=event, comment="Bravo !")

    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert message.to == [event.created_by.email]
    assert "en ligne" in message.subject
    assert event.title in message.body
    assert "Bravo !" in message.body
    assert message.tags == ["utilisateur", "coalition", "événement publié"]


@pytest.mark.django_db
def test_event_approved_comment_is_optional(event):
    ProMailer.event_approved(event=event)

    assert len(mail.outbox) == 1


@pytest.mark.django_db
def test_event_rejected_notifies_its_author(event):
    ProMailer.event_rejected(event=event, comment="Adresse incomplète.")

    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert message.to == [event.created_by.email]
    assert "refusé" in message.subject
    assert event.title in message.body
    assert "Adresse incomplète." in message.body
    assert message.tags == ["utilisateur", "coalition", "événement refusé"]


@pytest.mark.django_db
def test_event_modification_requested_notifies_its_author(event):
    ProMailer.event_modification_requested(event=event, message="Précisez l'adresse.")

    assert len(mail.outbox) == 1
    message = mail.outbox[0]
    assert message.to == [event.created_by.email]
    assert event.title in message.subject
    assert "Précisez l'adresse." in message.body
    assert message.tags == ["utilisateur", "coalition", "modification demandée"]


@pytest.mark.django_db
def test_event_modification_requested_links_to_the_edit_funnel(event):
    ProMailer.event_modification_requested(event=event, message="Précisez l'adresse.")

    message = mail.outbox[0]
    assert "/se-connecter/token/" in message.body
    assert f"evenements%2F{event.pk}%2Fmodifier%2F" in message.body
    event.created_by.refresh_from_db()
    assert event.created_by.login_token_hash


@pytest.mark.django_db
def test_event_updated_gives_its_organizer_the_connection_link_whomever_it_is_for(event):
    event.location_type = Event.LocationType.ONLINE
    event.online_url = "https://meet.example.com/abc"
    event.audience = Event.Audience.TARGETED
    event.target_roles = [Event.TargetRole.BENEFICIARY]

    ProMailer.event_updated(event=event)

    assert "https://meet.example.com/abc" in mail.outbox[0].body
