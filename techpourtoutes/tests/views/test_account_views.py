import re
from datetime import date, timedelta
from unittest.mock import patch
from urllib.parse import parse_qs, urlparse

import pytest
from django.contrib.messages import get_messages
from django.core import mail
from django.urls import reverse
from django.utils import timezone
from waffle.testutils import override_switch

from techpourtoutes.models import (
    Event,
    LegalRepresentativeAuthorization,
    Level,
    SavedEvent,
    TrainingExperience,
    User,
)
from techpourtoutes.utils.school_year import (
    current_school_year_end_date,
    current_school_year_start_date,
)


@pytest.mark.django_db
def test_show_account_requires_login(client):
    response = client.get(reverse("show_account"))

    assert response.status_code == 302
    assert reverse("login_request") in response["Location"]
    assert "next=" in response["Location"]


@pytest.mark.django_db
def test_show_account_renders_when_authenticated(client, pro):
    client.force_login(pro)

    response = client.get(reverse("show_account"))

    assert response.status_code == 200


@pytest.mark.django_db
def test_show_account_lists_its_cards_and_marks_itself_current_in_the_menu(client, pro):
    client.force_login(pro)

    content = client.get(reverse("show_account")).content.decode()

    cards = re.search(r'<ul class="grid[^>]*>(.*?)</ul>', content, re.DOTALL)[1]
    assert cards.count("<li") == cards.count("<h2") > 1
    current = re.findall(r'<a href="([^"]*)"\s+aria-current="([^"]*)"', content)
    assert current == [(reverse("show_account"), "page")]


@pytest.mark.django_db
def test_show_account_shows_discord_link_to_a_training_ambassador(
    client, settings, training_ambassador
):
    settings.FAVICON_DYNAMIC_ENABLED = True
    client.force_login(training_ambassador)

    content = client.get(reverse("show_account")).content.decode()

    assert "Accéder au serveur Discord" in content
    assert "Retrouvez toutes les ambassadrices étudiantes" in content
    assert "Retrouvez vos informations personnelles" in content
    assert "favicon-tpt-coalition.svg" in content


def _discord_button(content):
    return re.search(
        r"<(a|button)\b[^>]*>\s*<(?:div|span)[^>]*>\s*Accéder au serveur Discord", content
    )


@pytest.mark.django_db
def test_show_account_shows_the_discord_server_unavailable_while_the_switch_is_off(
    client, training_ambassador
):
    client.force_login(training_ambassador)

    with override_switch("discord", active=False):
        content = client.get(reverse("show_account")).content.decode()

    assert "Le serveur Discord est momentanément indisponible." in content
    button = _discord_button(content).group(0)
    assert 'aria-disabled="true"' in button
    assert "hx-get" not in button


@pytest.mark.django_db
def test_show_account_opens_the_discord_modal_to_an_ambassador_not_linked_yet(
    client, training_ambassador
):
    client.force_login(training_ambassador)

    with override_switch("discord", active=True):
        content = client.get(reverse("show_account")).content.decode()

    button = _discord_button(content).group(0)
    assert f'hx-get="{reverse("new_discord_membership_modal")}"' in button
    assert 'hx-target="#modal-container"' in button
    assert 'id="modal-container"' in content
    assert "momentanément indisponible" not in content


@pytest.mark.django_db
def test_show_account_sends_an_ambassador_who_accepted_the_terms_through_discord(
    client, training_ambassador
):
    training_ambassador.discord_terms_accepted_at = timezone.now()
    training_ambassador.save()
    client.force_login(training_ambassador)

    with override_switch("discord", active=True):
        content = client.get(reverse("show_account")).content.decode()

    button = _discord_button(content).group(0)
    assert f'href="{reverse("new_discord_membership")}"' in button
    assert 'target="_blank"' in button
    assert "hx-get" not in button


@pytest.mark.django_db
@pytest.mark.parametrize(
    ("account", "wording"),
    [
        ("pro", "Retrouvez les échanges avec votre mentorée"),
        ("beneficiary", "Retrouve les échanges avec ta mentore"),
    ],
)
def test_show_account_speaks_to_a_mentoring_member_in_her_own_register(
    client, request, account, wording
):
    user = request.getfixturevalue(account)
    user.jobirl_user_id = 42
    user.save()
    client.force_login(user)

    assert wording in client.get(reverse("show_account")).content.decode()


@pytest.mark.django_db
def test_show_account_shows_the_student_cards_to_a_training_ambassador(
    client, training_ambassador
):
    client.force_login(training_ambassador)

    content = client.get(reverse("show_account")).content.decode()

    for title in ("Profil", "Ambassadorat étudiant"):
        assert f"{title}<" in content
    # The other cards lead to pages reserved to beneficiaries or to pros.
    for title in (
        "Opportunités",
        "Événements",
        "Projet makeuses",
        "Mentorat",
        "Tes échanges",
        "Ambassadorat métier",
        "Stages &amp; alternances",
    ):
        assert f"{title}<" not in content


@pytest.mark.django_db
def test_show_account_speaks_to_a_training_ambassador_who_is_a_beneficiary_as_to_one(
    client, training_ambassador
):
    training_ambassador.is_beneficiary = True
    training_ambassador.save()
    client.force_login(training_ambassador)

    content = client.get(reverse("show_account")).content.decode()

    assert "Retrouve tes informations personnelles" in content
    assert "Retrouve toutes les ambassadrices étudiantes" in content
    assert "Mes événements" in content
    assert "Accéder au serveur Discord" in content
    assert "Devenir ambassadrice" not in content
    assert "Parler à une ambassadrice" not in content


@pytest.mark.django_db
def test_show_account_offers_a_student_of_a_partner_school_to_become_a_training_ambassador(
    client, beneficiary, higher_ed_school
):
    TrainingExperience.objects.create(
        user=beneficiary,
        school=higher_ed_school,
        out_of_scope_formation_name="Licence informatique",
        level=Level.BAC_3,
        start_date=current_school_year_start_date(),
        end_date=current_school_year_end_date(),
    )
    client.force_login(beneficiary)

    content = client.get(reverse("show_account")).content.decode()

    assert "Devenir ambassadrice" in content
    assert reverse("new_training_ambassador_role") in content


@pytest.mark.django_db
def test_show_account_only_shows_the_ambassadorship_to_a_student_of_another_school(
    client, beneficiary
):
    client.force_login(beneficiary)

    content = client.get(reverse("show_account")).content.decode()

    assert reverse("new_training_ambassador_role") not in content


@pytest.fixture
def partner_school_student(beneficiary, higher_ed_school):
    TrainingExperience.objects.create(
        user=beneficiary,
        school=higher_ed_school,
        out_of_scope_formation_name="Licence informatique",
        level=Level.BAC_3,
        start_date=current_school_year_start_date(),
        end_date=current_school_year_end_date(),
    )
    return beneficiary


def _apply(user, status):
    user.is_training_ambassador = True
    user.training_ambassador_status = status
    user.save()


@pytest.mark.django_db
def test_show_account_sends_a_candidate_to_the_webinar_in_a_new_tab(
    client, settings, partner_school_student
):
    settings.TRAINING_AMBASSADOR_WEBINAR_URL = "https://webinar.example.test/"
    _apply(partner_school_student, User.TrainingAmbassadorStatus.PENDING)
    client.force_login(partner_school_student)

    content = client.get(reverse("show_account")).content.decode()

    assert "Nous avons bien reçu ta demande" in content
    link = re.search(r'<a href="https://webinar\.example\.test/"(.*?)</a>', content, re.DOTALL)
    assert 'target="_blank"' in link.group(1)
    assert re.search(
        r"inscrire au webinaire\s*<span class=\"sr-only\"> \(nouvelle fenêtre\)", link.group(1)
    )
    assert "Accéder au serveur Discord" not in content
    assert "Devenir ambassadrice" not in content
    assert "Parler à une ambassadrice" not in content


@pytest.mark.django_db
def test_show_account_speaks_to_a_candidate_who_is_no_beneficiary_as_to_the_coalition(
    client, training_ambassador
):
    training_ambassador.training_ambassador_status = User.TrainingAmbassadorStatus.PENDING
    training_ambassador.save()
    client.force_login(training_ambassador)

    content = client.get(reverse("show_account")).content.decode()

    assert "Nous avons bien reçu votre demande" in content
    assert "Accéder au serveur Discord" not in content


@pytest.mark.django_db
def test_show_account_offers_a_rejected_student_of_a_partner_school_to_apply_again(
    client, partner_school_student
):
    _apply(partner_school_student, User.TrainingAmbassadorStatus.REJECTED)
    client.force_login(partner_school_student)

    content = client.get(reverse("show_account")).content.decode()

    assert "Ta demande n'a pas été retenue" in content
    assert "Je souhaite soumettre une nouvelle demande" in content
    assert reverse("new_training_ambassador_role") in content
    assert "Accéder au serveur Discord" not in content
    assert "Parler à une ambassadrice" in content


@pytest.mark.django_db
def test_show_account_tells_a_rejected_ambassador_who_may_not_apply_again_only_the_outcome(
    client, training_ambassador
):
    training_ambassador.training_ambassador_status = User.TrainingAmbassadorStatus.REJECTED
    training_ambassador.save()
    client.force_login(training_ambassador)

    content = client.get(reverse("show_account")).content.decode()

    assert "Votre demande n'a pas été retenue" in content
    assert "Je souhaite soumettre une nouvelle demande" not in content
    assert reverse("new_training_ambassador_role") not in content


@pytest.mark.django_db
def test_show_account_offers_a_rejected_ambassador_who_is_no_beneficiary_to_apply_again(
    client, training_ambassador, higher_ed_school
):
    training_ambassador.training_ambassador_status = User.TrainingAmbassadorStatus.REJECTED
    training_ambassador.save()
    TrainingExperience.objects.create(
        user=training_ambassador,
        school=higher_ed_school,
        out_of_scope_formation_name="Master informatique",
        level=Level.BAC_5,
        start_date=current_school_year_start_date(),
        end_date=current_school_year_end_date(),
    )
    client.force_login(training_ambassador)

    content = client.get(reverse("show_account")).content.decode()

    assert "Votre demande n'a pas été retenue" in content
    assert "Je souhaite soumettre une nouvelle demande" in content
    assert reverse("new_training_ambassador_role") in content


@pytest.mark.django_db
def test_show_account_never_offers_the_training_ambassador_to_a_pro(client, pro):
    client.force_login(pro)

    content = client.get(reverse("show_account")).content.decode()

    assert "Ambassadorat étudiant" not in content
    assert "Ambassadorat métier" in content


@pytest.mark.django_db
def test_show_account_offers_proposing_an_event_when_the_pro_has_none(client, pro):
    client.force_login(pro)

    response = client.get(reverse("show_account"))

    assert "Proposer un événement" in response.content.decode()


@pytest.mark.django_db
def test_show_account_offers_managing_the_events_once_the_pro_has_an_approved_one(
    client, pro, event
):
    event.status = Event.Status.APPROVED
    event.save()
    client.force_login(pro)

    content = client.get(reverse("show_account")).content.decode()

    assert "Gérer mes événements" in content
    assert "Vous avez 1 événement en cours ou à venir." in content
    assert reverse("index_pro_events") in content


@pytest.mark.django_db
def test_show_account_counts_every_approved_upcoming_event_of_the_pro(client, pro, event):
    event.status = Event.Status.APPROVED
    event.save()
    Event.objects.create(
        created_by=pro,
        title="Portes ouvertes",
        organizer="Numeum",
        subcategory=Event.Subcategory.OPEN_HOUSE,
        start_date=event.start_date,
        end_date=event.end_date,
        start_time=event.start_time,
        end_time=event.end_time,
        location_type=Event.LocationType.ONLINE,
        access_type=Event.AccessType.OPEN,
        price=0,
        status=Event.Status.APPROVED,
    )
    client.force_login(pro)

    content = client.get(reverse("show_account")).content.decode()

    assert "Vous avez 2 événements en cours ou à venir." in content


@pytest.mark.django_db
def test_show_account_offers_proposing_an_event_when_the_pro_event_awaits_moderation(
    client, pro, event
):
    client.force_login(pro)

    content = client.get(reverse("show_account")).content.decode()

    assert "Proposer un événement" in content
    assert "événement en cours ou à venir." not in content


@pytest.mark.django_db
def test_show_account_offers_proposing_an_event_when_the_pro_event_is_past(client, pro, event):
    event.status = Event.Status.APPROVED
    event.start_date = timezone.localdate() - timedelta(days=10)
    event.end_date = timezone.localdate() - timedelta(days=9)
    event.save()
    client.force_login(pro)

    content = client.get(reverse("show_account")).content.decode()

    assert "Proposer un événement" in content
    assert "événement en cours ou à venir." not in content


@pytest.mark.django_db
def test_show_account_counts_the_upcoming_events_the_beneficiary_saved(client, beneficiary, event):
    event.status = Event.Status.APPROVED
    event.save()
    SavedEvent.objects.create(event=event, beneficiary=beneficiary)
    client.force_login(beneficiary)

    content = client.get(reverse("show_account")).content.decode()

    assert "Tu as 1 événement enregistré." in content


@pytest.mark.django_db
def test_show_account_invites_the_beneficiary_to_browse_when_she_saved_none(
    client, beneficiary, event
):
    event.status = Event.Status.APPROVED
    event.save()
    client.force_login(beneficiary)

    content = client.get(reverse("show_account")).content.decode()

    assert "Retrouve tes événements enregistrés" in content
    assert not re.search(r"Tu as \d", content)


@pytest.mark.django_db
def test_show_account_ignores_the_past_events_the_beneficiary_saved(client, beneficiary, event):
    event.status = Event.Status.APPROVED
    event.start_date = timezone.localdate() - timedelta(days=10)
    event.end_date = timezone.localdate() - timedelta(days=9)
    event.save()
    SavedEvent.objects.create(event=event, beneficiary=beneficiary)
    client.force_login(beneficiary)

    content = client.get(reverse("show_account")).content.decode()

    assert "Retrouve tes événements enregistrés" in content


@pytest.mark.django_db
def test_show_account_offers_a_training_ambassador_exchange_to_the_beneficiary(
    client, beneficiary
):
    client.force_login(beneficiary)

    content = client.get(reverse("show_account")).content.decode()

    assert "TechPourToutes peut te mettre en relation avec une étudiante" in content
    assert "Tu as demandé à être mise en relation" not in content


@pytest.mark.django_db
def test_show_account_acknowledges_the_training_ambassador_request_once_sent(client, beneficiary):
    beneficiary.has_requested_training_ambassador = True
    beneficiary.save()
    client.force_login(beneficiary)

    content = client.get(reverse("show_account")).content.decode()

    assert "Tu as demandé à être mise en relation" in content
    assert "TechPourToutes peut te mettre en relation avec une étudiante" not in content


@pytest.mark.django_db
def test_show_account_shows_the_job_postings_card(client, beneficiary):
    client.force_login(beneficiary)

    content = client.get(reverse("show_account")).content.decode()

    assert reverse("index_beneficiary_job_postings") in content


def _welcome_modal(client, beneficiary):
    client.force_login(beneficiary)
    session = client.session
    session["show_welcome_modal"] = True
    session.save()
    return client.get(reverse("show_account")).content.decode()


@pytest.mark.django_db
def test_show_account_welcome_modal_announces_a_call_about_mentoring(
    client, beneficiary, authorization
):

    content = _welcome_modal(client, beneficiary)

    assert "Pour le mentorat, tu seras contactée prochainement" in content


@pytest.mark.django_db
def test_show_account_welcome_modal_announces_a_call_about_the_training_ambassador(
    client, beneficiary
):
    beneficiary.has_requested_training_ambassador = True
    beneficiary.save()

    content = _welcome_modal(client, beneficiary)

    assert "Pour échanger avec une ambassadrice, tu seras contactée prochainement" in content


@pytest.mark.django_db
def test_show_account_welcome_modal_announces_no_call_when_she_asked_for_nothing(
    client, beneficiary
):
    content = _welcome_modal(client, beneficiary)

    assert "Bienvenue au club" in content
    assert "tu seras contactée prochainement" not in content


@pytest.mark.django_db
def test_show_account_welcome_modal_is_labelled_by_its_title_below_the_image(client, beneficiary):
    content = _welcome_modal(client, beneficiary)

    assert 'aria-labelledby="modal-title"' in content
    assert content.index("bienvenue.webp") < content.index('id="modal-title"')


@pytest.mark.django_db
def test_show_user_info_requires_login(client):
    response = client.get(reverse("show_user_info"))

    assert response.status_code == 302
    assert reverse("login_request") in response["Location"]


@pytest.mark.django_db
def test_show_user_info_returns_info_card(client, pro):
    client.force_login(pro)

    response = client.get(reverse("show_user_info"))

    assert response.status_code == 200
    assert "Alice" in response.content.decode()


@pytest.mark.django_db
def test_edit_user_requires_login(client):
    response = client.get(reverse("edit_user"))

    assert response.status_code == 302
    assert reverse("login_request") in response["Location"]


@pytest.mark.django_db
def test_edit_user_get_renders_form(client, pro):
    client.force_login(pro)

    response = client.get(reverse("edit_user"))

    assert response.status_code == 200
    assert "form" in response.context
    assert re.search(r'<input\s+type="tel"[^>]*name="phone"', response.content.decode())
    assert re.search(r"<form [^>]*novalidate", response.content.decode())
    assert re.search(r'name="first_name"\s+autocomplete="given-name"', response.content.decode())
    assert 'autocomplete="first_name"' not in response.content.decode()
    structure_name = re.search(
        r'<input(?![^>]*hidden)[^>]*name="structure_name"[^>]*>', response.content.decode()
    )
    assert 'aria-required="true"' in structure_name[0]


@pytest.mark.django_db
def test_update_user_valid_saves_and_returns_info_card(client, pro):
    client.force_login(pro)

    response = client.post(
        reverse("update_user"),
        data={
            "first_name": "Béatrice",
            "last_name": "Dupont",
            "phone": "+33698765432",
            "structure_type": "public_institution",
            "structure_name": "CNRS",
            "job_title": "Ingénieure",
            "postal_code": "69001",
        },
    )

    assert response.status_code == 200
    pro.refresh_from_db()
    assert pro.first_name == "Béatrice"
    assert pro.job_title == "Ingénieure"
    assert pro.postal_code == "69001"
    assert pro.structure_type == "public_institution"


@pytest.mark.django_db
def test_update_user_invalid_returns_form_with_errors(client, pro):
    client.force_login(pro)

    response = client.post(
        reverse("update_user"),
        data={"postal_code": "not-a-postcode"},
    )

    assert response.status_code == 200
    assert response.context["form"].errors


@pytest.mark.django_db
def test_show_user_info_displays_beneficiary_birth_date(client, beneficiary):
    client.force_login(beneficiary)

    response = client.get(reverse("show_user_info"))

    assert response.status_code == 200
    assert "15/03/2008" in response.content.decode()


@pytest.mark.django_db
def test_show_user_info_displays_the_birth_date_of_a_training_ambassador(
    client, training_ambassador
):
    training_ambassador.birth_date = date(2004, 5, 2)
    training_ambassador.save()
    client.force_login(training_ambassador)

    assert "02/05/2004" in client.get(reverse("show_user_info")).content.decode()


@pytest.mark.django_db
def test_edit_user_shows_a_training_ambassador_her_birth_date_she_may_not_change(
    client, training_ambassador
):
    training_ambassador.birth_date = date(2004, 5, 2)
    training_ambassador.save()
    client.force_login(training_ambassador)

    content = client.get(reverse("edit_user")).content.decode()
    field = re.search(r'<input[^>]*name="birth_date"[^>]*>', content).group(0)
    assert 'value="2004-05-02"' in field
    assert "disabled" in field

    client.post(
        reverse("update_user"),
        data={"first_name": "Lina", "last_name": "Bernard", "birth_date": "1990-01-01"},
    )
    training_ambassador.refresh_from_db()
    assert training_ambassador.birth_date == date(2004, 5, 2)


@pytest.mark.django_db
def test_edit_user_get_renders_form_for_beneficiary(client, beneficiary):
    client.force_login(beneficiary)

    response = client.get(reverse("edit_user"))

    assert response.status_code == 200
    assert response.context["form"].initial["first_name"] == "Jade"
    # <input type="date"> ignores the localised fr format, so the value must be ISO.
    assert 'value="2008-03-15"' in response.content.decode()


@pytest.mark.django_db
def test_update_user_valid_saves_beneficiary_and_returns_info_card(client, beneficiary):
    client.force_login(beneficiary)

    response = client.post(
        reverse("update_user"),
        data={"first_name": "Léa", "last_name": "Petit", "birth_date": "2008-03-15"},
    )

    assert response.status_code == 200
    beneficiary.refresh_from_db()
    assert beneficiary.first_name == "Léa"


@pytest.mark.django_db
def test_show_beneficiary_legal_rep_redirects_when_not_registered_for_mentoring(
    client, beneficiary
):
    client.force_login(beneficiary)

    response = client.get(reverse("show_beneficiary_legal_rep"), follow=True)

    assert response.status_code == 200
    assert response.redirect_chain[-1][0] == reverse("show_account")
    messages_list = [str(m) for m in response.context["messages"]]
    assert any("pas encore inscrite" in m for m in messages_list)


@pytest.mark.django_db
def test_edit_beneficiary_legal_rep_redirects_when_not_registered_for_mentoring(
    client, beneficiary
):
    client.force_login(beneficiary)

    response = client.get(reverse("edit_beneficiary_legal_rep"), follow=True)

    assert response.status_code == 200
    assert response.redirect_chain[-1][0] == reverse("show_account")
    messages_list = [str(m) for m in response.context["messages"]]
    assert any("pas encore inscrite" in m for m in messages_list)


@pytest.mark.django_db
def test_update_beneficiary_legal_rep_redirects_when_not_registered_for_mentoring(
    client, beneficiary
):
    client.force_login(beneficiary)

    response = client.post(
        reverse("update_beneficiary_legal_rep"),
        data={
            "legal_representative_name": "Nouveau Nom",
            "legal_representative_email": "autre@example.com",
        },
        follow=True,
    )

    assert response.status_code == 200
    assert response.redirect_chain[-1][0] == reverse("show_account")
    assert not LegalRepresentativeAuthorization.objects.exists()


@pytest.mark.django_db
def test_edit_beneficiary_legal_rep_is_blocked_once_signed(client, beneficiary, authorization):
    """A signed authorization is a proof: the form has nothing left to correct."""
    authorization.status = LegalRepresentativeAuthorization.Status.SIGNED
    authorization.save()
    client.force_login(beneficiary)

    response = client.get(reverse("edit_beneficiary_legal_rep"))

    assert response.status_code == 200
    assert "form" not in response.context
    assert "marie.petit@example.com" in response.content.decode()


@pytest.mark.django_db
def test_edit_beneficiary_legal_rep_prefills_the_pending_request(
    client, beneficiary, authorization
):
    client.force_login(beneficiary)

    response = client.get(reverse("edit_beneficiary_legal_rep"))

    assert response.context["form"]["legal_representative_email"].value() == (
        "marie.petit@example.com"
    )


@pytest.mark.django_db
def test_update_beneficiary_legal_rep_replaces_the_pending_request(
    client, beneficiary, authorization
):
    client.force_login(beneficiary)

    response = client.post(
        reverse("update_beneficiary_legal_rep"),
        data={
            "legal_representative_name": "Nouveau Nom",
            "legal_representative_email": "autre@example.com",
        },
    )

    assert response.status_code == 200
    replacement = LegalRepresentativeAuthorization.objects.get()
    assert replacement.token != authorization.token
    assert replacement.legal_representative_name == "Nouveau Nom"
    assert replacement.legal_representative_email == "autre@example.com"
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == ["autre@example.com"]


@pytest.mark.django_db
def test_update_beneficiary_legal_rep_skips_notification_when_unchanged(
    client, beneficiary, authorization
):
    client.force_login(beneficiary)

    response = client.post(
        reverse("update_beneficiary_legal_rep"),
        data={
            "legal_representative_name": "Marie Petit",
            "legal_representative_email": "marie.petit@example.com",
        },
    )

    assert response.status_code == 200
    assert len(mail.outbox) == 0
    assert LegalRepresentativeAuthorization.objects.get().token == authorization.token


@pytest.mark.django_db
def test_update_beneficiary_legal_rep_is_blocked_once_signed(client, beneficiary, authorization):
    authorization.status = LegalRepresentativeAuthorization.Status.SIGNED
    authorization.save()
    client.force_login(beneficiary)

    response = client.post(
        reverse("update_beneficiary_legal_rep"),
        data={
            "legal_representative_name": "Nouveau Nom",
            "legal_representative_email": "autre@example.com",
        },
    )

    assert response.status_code == 200
    authorization.refresh_from_db()
    assert authorization.legal_representative_email == "marie.petit@example.com"


@pytest.mark.django_db
def test_destroy_user_get_not_allowed(client, pro):
    client.force_login(pro)

    response = client.get(reverse("destroy_user"))

    assert response.status_code == 405


@pytest.mark.django_db
def test_destroy_user_requires_login(client):
    response = client.post(reverse("destroy_user"))

    assert response.status_code == 302
    assert reverse("login_request") in response["Location"]


@pytest.mark.django_db
def test_destroy_user_with_invalid_form_rerenders_modal(client, pro):
    client.force_login(pro)

    response = client.post(reverse("destroy_user"), data={})

    assert response.status_code == 200
    assert "form" in response.context
    assert response.context["form"].errors

    pro.refresh_from_db()
    assert pro.is_active


@patch("techpourtoutes.views.account_views.SoftDeleteUser")
@pytest.mark.django_db
def test_destroy_user_post_valid_logs_out_redirects_and_shows_success_message(
    mock_service,
    client,
    pro,
):
    client.force_login(pro)

    mock_service.return_value.failure = False

    response = client.post(
        reverse("destroy_user"),
        data={"confirm_delete": True},
    )

    mock_service.assert_called_once_with(user=pro)

    assert response.status_code == 200
    assert response["HX-Redirect"] == "/"

    assert client.session.get("_auth_user_id") is None

    stored = [str(m) for m in get_messages(response.wsgi_request)]
    assert any("Le compte a bien été supprimé." in m for m in stored)


@patch("techpourtoutes.views.account_views.SoftDeleteUser")
@pytest.mark.django_db
def test_destroy_user_post_valid_calls_service_with_beneficiary_instance(
    mock_service,
    client,
    beneficiary,
):
    client.force_login(beneficiary)

    mock_service.return_value.failure = False

    client.post(
        reverse("destroy_user"),
        data={"confirm_delete": True},
    )

    called_user = mock_service.call_args.kwargs["user"]
    assert called_user.is_beneficiary
    assert called_user.pk == beneficiary.pk


def _token_from_redirect(response):
    return parse_qs(urlparse(response.url).query)["token"][0]


def _token_from_hx_redirect(response):
    return parse_qs(urlparse(response["HX-Redirect"]).query)["token"][0]


@pytest.mark.django_db
def test_edit_user_email_get_renders_inline_form(client, pro):
    client.force_login(pro)

    response = client.get(reverse("edit_user_email"))

    assert response.status_code == 200
    assert "form" in response.context
    assert 'id="account-email-section"' in response.content.decode()
    assert re.search(r'<input\s+type="email"[^>]*name="email"', response.content.decode())
    assert "Nouvelle adresse mail*" in response.content.decode()
    assert "Les champs suivis d'un astérisque (*) sont obligatoires." in response.content.decode()
    assert 'aria-required="true"' in response.content.decode()


@pytest.mark.django_db
def test_show_user_email_get_renders_display_section(client, pro):
    client.force_login(pro)

    response = client.get(reverse("show_user_email"))

    assert response.status_code == 200
    assert "Changer mon adresse mail" in response.content.decode()


@patch("techpourtoutes.models.user.generate_numeric_code", return_value="123456")
@pytest.mark.django_db
def test_create_user_email_change_valid_mails_current_and_hx_redirects(_code, client, pro):
    client.force_login(pro)

    response = client.post(reverse("create_user_email_change"), data={"email": "new@example.com"})

    assert response.status_code == 200
    assert reverse("show_user_email_verification") in response["HX-Redirect"]
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [pro.email]


@pytest.mark.django_db
def test_create_user_email_change_invalid_rerenders_with_errors(client, pro):
    client.force_login(pro)

    response = client.post(reverse("create_user_email_change"), data={"email": pro.email})

    assert response.status_code == 200
    assert response.context["form"].errors
    assert len(mail.outbox) == 0


@pytest.mark.django_db
def test_show_user_email_verification_shows_masked_recipient(client, pro):
    client.force_login(pro)
    token = pro.issue_email_change_token("new@example.com", "current")

    response = client.get(reverse("show_user_email_verification"), data={"token": token})

    assert response.status_code == 200
    assert "a***e@example.com" in response.content.decode()


@pytest.mark.django_db
def test_show_user_email_verification_bad_token_redirects_to_account(client, pro):
    client.force_login(pro)

    response = client.get(reverse("show_user_email_verification"), data={"token": "garbage"})

    assert response.status_code == 302
    assert response.url == reverse("show_account")


@patch("techpourtoutes.models.user.generate_numeric_code", return_value="123456")
@pytest.mark.django_db
def test_update_user_email_wrong_code_rerenders(_code, client, pro):
    client.force_login(pro)
    pro.set_email_change_code()
    token = pro.issue_email_change_token("new@example.com", "current")

    response = client.post(reverse("update_user_email"), data={"token": token, "code": "000000"})

    assert response.status_code == 200
    pro.refresh_from_db()
    assert pro.email_change_attempts == 1


@patch("techpourtoutes.models.user.generate_numeric_code", return_value="123456")
@pytest.mark.django_db
def test_update_user_email_full_flow_updates_email(_code, client, pro):
    client.force_login(pro)

    start = client.post(reverse("create_user_email_change"), data={"email": "new@example.com"})
    current_token = _token_from_hx_redirect(start)

    verify_current = client.post(
        reverse("update_user_email"), data={"token": current_token, "code": "123456"}
    )
    assert verify_current.status_code == 302
    assert mail.outbox[-1].to == ["new@example.com"]
    new_token = _token_from_redirect(verify_current)

    verify_new = client.post(
        reverse("update_user_email"), data={"token": new_token, "code": "123456"}
    )

    assert verify_new.status_code == 302
    assert verify_new.url == reverse("show_account")
    pro.refresh_from_db()
    assert pro.email == "new@example.com"
    assert pro.username == "new@example.com"
    stored = [str(m) for m in get_messages(verify_new.wsgi_request)]
    assert any("adresse mail a bien été modifiée" in m for m in stored)


@patch("techpourtoutes.models.user.generate_numeric_code", return_value="123456")
@pytest.mark.django_db
def test_create_user_email_code_remails(_code, client, pro):
    client.force_login(pro)
    pro.set_email_change_code()
    token = pro.issue_email_change_token("new@example.com", "current")

    response = client.post(reverse("create_user_email_code"), data={"token": token})

    assert response.status_code == 302
    assert len(mail.outbox) == 1
    assert mail.outbox[0].to == [pro.email]
    stored = [str(m) for m in get_messages(response.wsgi_request)]
    assert "Un nouveau code a été envoyé par mail." in stored


@pytest.mark.django_db
def test_show_account_shows_communication_checkbox_checked_when_synced(client, pro):
    client.force_login(pro)
    content = client.get(reverse("show_user")).content.decode()
    assert "Je veux recevoir ponctuellement des nouvelles de TechPourToutes" in content
    assert "account-communication-card" in content
    assert "checked" in content


@pytest.mark.django_db
def test_update_user_communication_opt_in_enables_brevo_sync(client, pro):
    pro.brevo_sync_enabled = False
    pro.save()
    client.force_login(pro)

    response = client.post(reverse("update_user_communication"), data={"newsletter_consent": "on"})

    assert response.status_code == 200
    pro.refresh_from_db()
    assert pro.brevo_sync_enabled is True


@pytest.mark.django_db
def test_update_user_communication_opt_out_disables_brevo_sync(client, pro):
    client.force_login(pro)

    response = client.post(reverse("update_user_communication"), data={})

    assert response.status_code == 200
    pro.refresh_from_db()
    assert pro.brevo_sync_enabled is False


@pytest.mark.django_db(transaction=True)
def test_update_user_communication_opt_out_dispatches_delete(client, pro):
    client.force_login(pro)

    with patch("techpourtoutes.signals.delete_brevo_contact_task") as delete_task:
        client.post(reverse("update_user_communication"), data={})

    delete_task.delay.assert_called_once_with(ext_id=str(pro.pk), list_ids=[16, 42, 43, 77])


@pytest.mark.django_db
def test_update_user_communication_works_for_beneficiary(client, beneficiary):
    client.force_login(beneficiary)

    response = client.post(reverse("update_user_communication"), data={"newsletter_consent": "on"})

    assert response.status_code == 200
    beneficiary.refresh_from_db()
    assert beneficiary.brevo_sync_enabled is True


@pytest.mark.django_db(transaction=True)
def test_update_user_dispatches_a_brevo_upsert(client, pro):
    client.force_login(pro)

    with patch("techpourtoutes.signals.upsert_brevo_contact_task") as upsert_task:
        client.post(
            reverse("update_user"),
            data={
                "first_name": "Béatrice",
                "last_name": "Dupont",
                "structure_type": "public_institution",
                "structure_name": "CNRS",
                "job_title": "Ingénieure",
                "postal_code": "69001",
            },
        )

    assert upsert_task.delay.call_args.kwargs["instance_pk"] == str(pro.pk)


@patch("techpourtoutes.models.user.generate_numeric_code", return_value="123456")
@pytest.mark.django_db(transaction=True)
def test_update_user_email_dispatches_a_brevo_upsert_of_the_new_address(_code, client, pro):
    client.force_login(pro)
    start = client.post(reverse("create_user_email_change"), data={"email": "new@example.com"})
    verify_current = client.post(
        reverse("update_user_email"),
        data={"token": _token_from_hx_redirect(start), "code": "123456"},
    )

    with patch("techpourtoutes.signals.upsert_brevo_contact_task") as upsert_task:
        client.post(
            reverse("update_user_email"),
            data={"token": _token_from_redirect(verify_current), "code": "123456"},
        )

    assert upsert_task.delay.call_args.kwargs["instance_pk"] == str(pro.pk)


@pytest.mark.django_db(transaction=True)
def test_destroy_user_dispatches_the_brevo_contact_deletion(client, pro):
    client.force_login(pro)

    with patch("techpourtoutes.signals.delete_brevo_contact_task") as delete_task:
        client.post(reverse("destroy_user"), data={"confirm_delete": True})

    delete_task.delay.assert_called_once_with(ext_id=str(pro.pk), list_ids=[16, 42, 43, 77])


@patch("techpourtoutes.models.user.generate_numeric_code", return_value="123456")
@pytest.mark.django_db(transaction=True)
def test_update_user_email_of_a_beneficiary_dispatches_a_brevo_upsert(_code, client, beneficiary):
    beneficiary.brevo_sync_enabled = True
    beneficiary.save()
    client.force_login(beneficiary)
    start = client.post(reverse("create_user_email_change"), data={"email": "new@example.com"})
    verify_current = client.post(
        reverse("update_user_email"),
        data={"token": _token_from_hx_redirect(start), "code": "123456"},
    )

    with patch("techpourtoutes.signals.upsert_brevo_contact_task") as upsert_task:
        client.post(
            reverse("update_user_email"),
            data={"token": _token_from_redirect(verify_current), "code": "123456"},
        )

    assert upsert_task.delay.call_args.kwargs["instance_pk"] == str(beneficiary.pk)


@pytest.mark.django_db
def test_update_user_saves_the_profile_of_a_training_ambassador(client, training_ambassador):
    client.force_login(training_ambassador)

    client.post(
        reverse("update_user"),
        data={"first_name": "Lina", "last_name": "Bernard", "postal_code": "75013"},
    )

    training_ambassador.refresh_from_db()
    assert training_ambassador.postal_code == "75013"


@pytest.mark.django_db
def test_every_page_asks_a_training_ambassador_without_a_birth_date_to_complete_her_profile(
    client, training_ambassador
):
    client.force_login(training_ambassador)

    content = client.get(reverse("program_home")).content.decode()

    assert reverse("edit_training_ambassador_missing_information_modal") in content


@pytest.mark.django_db
def test_no_page_asks_a_pro_to_complete_her_profile(client, pro):
    client.force_login(pro)

    content = client.get(reverse("show_account")).content.decode()

    assert reverse("edit_training_ambassador_missing_information_modal") not in content


@pytest.mark.django_db
def test_edit_training_ambassador_missing_information_modal_cannot_be_closed(
    client, training_ambassador
):
    client.force_login(training_ambassador)

    content = client.get(
        reverse("edit_training_ambassador_missing_information_modal")
    ).content.decode()

    assert "Mise à jour de votre profil" in content
    assert 'aria-label="Fermer"' not in content
    assert 'hx-on:cancel="event.preventDefault()"' in content


@pytest.mark.django_db
def test_edit_training_ambassador_missing_information_modal_is_only_for_whom_it_concerns(
    client, pro
):
    client.force_login(pro)

    assert (
        client.get(reverse("edit_training_ambassador_missing_information_modal")).status_code
        == 404
    )


@pytest.mark.django_db
def test_update_training_ambassador_missing_information_reloads_the_page_once_completed(
    client, training_ambassador
):
    client.force_login(training_ambassador)

    response = client.post(
        reverse("update_training_ambassador_missing_information"),
        {"birth_date": "2004-05-02", "level": "bac_3"},
    )

    assert response["HX-Refresh"] == "true"
    training_ambassador.refresh_from_db()
    assert training_ambassador.birth_date == date(2004, 5, 2)


@pytest.mark.django_db
def test_update_training_ambassador_missing_information_keeps_the_modal_while_invalid(
    client, training_ambassador
):
    client.force_login(training_ambassador)

    response = client.post(
        reverse("update_training_ambassador_missing_information"), {"birth_date": ""}
    )

    assert response.status_code == 200
    assert "Mise à jour de votre profil" in response.content.decode()
