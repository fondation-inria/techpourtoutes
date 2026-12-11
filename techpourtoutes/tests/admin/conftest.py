import pytest
from django_otp import DEVICE_ID_SESSION_KEY
from django_otp.plugins.otp_totp.models import TOTPDevice

from techpourtoutes.models import Beneficiary, LegalRepresentativeAuthorization, Pro


@pytest.fixture
def admin_pro(pro):
    pro.is_staff = True
    pro.is_superuser = True
    pro.save()
    pro.set_password("initial-pass")
    pro.save(update_fields=["password"])
    return pro


def _verified_client(client, user):
    device = TOTPDevice.objects.create(user=user, name="default", confirmed=True)
    client.force_login(user)
    session = client.session
    session[DEVICE_ID_SESSION_KEY] = device.persistent_id
    session.save()
    return client


@pytest.fixture
def verified_admin_client(client, admin_pro):
    return _verified_client(client, admin_pro)


@pytest.fixture
def verified_moderator_client(client, moderator_pro, settings):
    """She only moderates the events of the types of structure whose team she belongs to: she
    is put in the one following `pro` — author of `event`, and herself."""
    moderator_pro.structure_type = Pro.StructureType.ASSOCIATION
    moderator_pro.save()
    settings.COALITION_ASSOCIATION_RECIPIENTS = [moderator_pro.email]
    return _verified_client(client, moderator_pro)


@pytest.fixture
def verified_training_ambassador_team_client(client, moderator_pro, settings):
    """A Chargée de mission of the team following the training ambassadors."""
    settings.COALITION_TRAINING_AMBASSADOR_RECIPIENTS = [moderator_pro.email]
    return _verified_client(client, moderator_pro)


CHANGELIST = "admin:techpourtoutes_pro_changelist"


def _make_pro_with_engagements(email, first_name, last_name, engagements):
    pro = Pro(
        username=email,
        civility=Pro.Civility.MADAME,
        first_name=first_name,
        last_name=last_name,
        email=email,
        engagements=engagements,
    )
    pro.save()
    return pro


@pytest.fixture
def pros(db):
    return {
        "mentor": _make_pro_with_engagements(
            "emma@example.com", "Emma", "Martin", [Pro.Engagement.MENTOR]
        ),
        "sponsor": _make_pro_with_engagements(
            "bob@example.com", "Bob", "Lefevre", [Pro.Engagement.SPONSOR]
        ),
        "ambassador": _make_pro_with_engagements(
            "carol@example.com", "Carol", "Moreau", [Pro.Engagement.WORK_AMBASSADOR]
        ),
    }


def _make_beneficiary(email, first_name, legal_representative_email="", **overrides):
    beneficiary = Beneficiary(
        username=email, first_name=first_name, last_name="Test", email=email, **overrides
    )
    beneficiary.save()
    if legal_representative_email:
        LegalRepresentativeAuthorization(
            beneficiary=beneficiary,
            legal_representative_name="Parent Test",
            legal_representative_email=legal_representative_email,
            status="signed" if beneficiary.jobirl_user_id else "pending",
        ).save()
    return beneficiary


@pytest.fixture
def beneficiaries_by_mentoring_status(db):
    return {
        "not_concerned": _make_beneficiary("diane@example.com", "Diane"),
        "pending": _make_beneficiary(
            "elise@example.com", "Elise", legal_representative_email="parent@example.com"
        ),
        "registered": _make_beneficiary(
            "fanny@example.com",
            "Fanny",
            legal_representative_email="parent2@example.com",
            jobirl_user_id=42,
        ),
    }
