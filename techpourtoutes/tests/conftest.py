from datetime import date, time, timedelta
from decimal import Decimal
from xml.sax.saxutils import escape

import boto3
import httpx
import pytest
from django.contrib.auth.models import Group
from django.utils import timezone
from moto import mock_aws

from techpourtoutes.models import (
    Beneficiary,
    Event,
    Formation,
    FormationAction,
    JobPosting,
    LegalRepresentativeAuthorization,
    Level,
    ManifesteSignature,
    Pro,
    School,
    TrainingAmbassador,
    TrainingExperience,
    User,
)
from techpourtoutes.utils import object_storage


@pytest.fixture
def mock_geocoding(httpx_mock):
    """The address search asks one Géoplateforme index at a time, so each needs its own
    payload — matched on the `index` parameter rather than on call order."""

    def register(*, addresses=(), pois=()):
        def respond(request):
            wanted = pois if request.url.params["index"] == "poi" else addresses
            return httpx.Response(200, json={"features": list(wanted)})

        httpx_mock.add_callback(respond, is_reusable=True)

    return register


@pytest.fixture
def s3_location():
    """The key prefix of `s3_storages`: override it to stand in for a review app."""
    return ""


@pytest.fixture
def s3_storages(settings, s3_location):
    """Both object storages on an in-memory S3, their buckets created.

    Mind that moto stores whatever is put to it: it does not enforce the signed headers.
    """
    with mock_aws():
        settings.STORAGES = settings.STORAGES | object_storage.settings_dictionary(
            private_bucket="tpt-test-private",
            public_bucket="tpt-test-public",
            public_object_acl="public-read",
            private_url_ttl=settings.S3_PRIVATE_URL_TTL,
            endpoint_url="",
            region_name="us-east-1",
            access_key="test",
            secret_key="test",
            location=s3_location,
        )
        client = boto3.client("s3", region_name="us-east-1")
        for bucket in ("tpt-test-private", "tpt-test-public"):
            client.create_bucket(Bucket=bucket)
        yield client


@pytest.fixture
def event_moderator_group(db):
    """The group the migration creates: the permissions a Chargée de mission is granted."""

    return Group.objects.get(name="Chargée de mission")


@pytest.fixture
def moderator_pro(pro, event_moderator_group):
    pro.is_staff = True
    pro.save()
    pro.groups.add(event_moderator_group)
    return pro


@pytest.fixture
def pro(db):
    pro = Pro(
        username="alice@example.com",
        civility=Pro.Civility.MADAME,
        first_name="Alice",
        last_name="Martin",
        email="alice@example.com",
        phone="+33612345678",
        postal_code="75001",
        job_title="Chercheuse",
        structure_name="Inria",
        brevo_sync_enabled=True,
    )
    pro.save()
    return pro


@pytest.fixture
def training_ambassador(db):
    """A student of a partner school, whose request the team approved."""
    ambassador = TrainingAmbassador(
        username="lina@example.com",
        civility=TrainingAmbassador.Civility.MADAME,
        first_name="Lina",
        last_name="Bernard",
        email="lina@example.com",
        brevo_sync_enabled=True,
        training_ambassador_status=TrainingAmbassador.TrainingAmbassadorStatus.APPROVED,
    )
    ambassador.save()
    return ambassador


@pytest.fixture
def higher_ed_school(db):
    school = School(
        onisep_id="490",
        name="Université Paris-Saclay",
        acronym="UPSaclay",
        siret="13002602400054",
        uai="0911101X",
        higher_ed=True,
        training_ambassador_eligible=True,
    )
    school.save()
    return school


@pytest.fixture
def school(db):
    school = School(
        onisep_id="14008",
        uai="0750001A",
        name="Lycée Voltaire",
        postal_code="75011",
        secondary=True,
    )
    school.save()
    return school


@pytest.fixture
def beneficiary(db):

    beneficiary = Beneficiary(
        username="jade@example.com",
        first_name="Jade",
        last_name="Petit",
        email="jade@example.com",
        phone="+33612345678",
        birth_date=date(2008, 3, 15),
    )
    beneficiary.save()
    return beneficiary


@pytest.fixture
def authorization(beneficiary):
    """A minor's pending request, as sent to the legal representative she named."""
    authorization = LegalRepresentativeAuthorization(
        beneficiary=beneficiary,
        legal_representative_name="Marie Petit",
        legal_representative_email="marie.petit@example.com",
    )
    authorization.save()
    return authorization


@pytest.fixture
def formation(school):
    formation = Formation(onisep_id="7118", name="Spécialité mathématiques", secondary=True)
    formation.save()
    FormationAction(onisep_id="69395", formation=formation, school=school).save()
    return formation


@pytest.fixture
def higher_ed_formation(higher_ed_school):
    formation = Formation(onisep_id="9701", name="Master Informatique", higher_ed=True)
    formation.save()
    FormationAction(onisep_id="69396", formation=formation, school=higher_ed_school).save()
    return formation


@pytest.fixture
def experience(pro, higher_ed_school, higher_ed_formation):

    return TrainingExperience.objects.create(
        user=pro,
        school=higher_ed_school,
        formation=higher_ed_formation,
        level=Level.BAC_3,
        start_date=date(2019, 9, 1),
        end_date=date(2020, 8, 31),
    )


@pytest.fixture
def beneficiary_experience(beneficiary, school, formation):

    return TrainingExperience.objects.create(
        user=beneficiary,
        school=school,
        formation=formation,
        level=Level.TERMINALE,
        start_date=date(2023, 9, 1),
        end_date=date(2024, 8, 31),
    )


@pytest.fixture
def event(pro):
    """A geocoded, upcoming event — the nominal case the autocomplete produces."""

    start = timezone.localdate() + timedelta(days=30)
    event = Event(
        created_by=pro,
        title="Salon des métiers du numérique",
        organizer="Numeum",
        subcategory=Event.Subcategory.SALON,
        start_date=start,
        end_date=start + timedelta(days=1),
        start_time=time(9, 0),
        end_time=time(18, 0),
        location_type=Event.LocationType.PHYSICAL,
        address="8 Boulevard du Port",
        postal_code="80000",
        city="Amiens",
        cog_code="80021",
        longitude=2.29009,
        latitude=49.897443,
        ban_id="80021_6590_00008",
        access_type=Event.AccessType.OPEN,
        price=Decimal("0"),
    )
    event.save()
    return event


@pytest.fixture
def job_posting(db):
    job_posting = JobPosting(
        source=JobPosting.Source.MYFUTURE,
        external_id="mf-1",
        title="Développeuse web",
        company_name="Octo",
        description="Une alternance en développement.",
        city="Paris",
        domains=[JobPosting.Domain.DEVELOPPEMENT],
        category=JobPosting.Category.APPRENTICESHIP,
        published_at=timezone.now(),
        url="https://www.myfuture.fr/offre/1",
    )
    job_posting.save()
    return job_posting


@pytest.fixture
def sign_manifeste(db):
    """Signs the manifeste page with an address."""

    def sign(email, **overrides):
        signature = ManifesteSignature(
            **{
                "first_name": "Ada",
                "last_name": "Lovelace",
                "email": email,
                "structure_name": "Inria",
                **overrides,
            }
        )
        signature.save()
        return signature

    return sign


ONISEP = "https://www.onisep.fr/http/redirection"


@pytest.fixture
def school_record():
    """One row of an Onisep "structures d'enseignement" file, with its real keys."""

    def build(onisep_id="14008", **overrides):
        return {
            "code_uai": "0383399N",
            "n_siret": "19381912500231",
            "type_detablissement": "école d'ingénieurs",
            "nom": "École nationale supérieure d'informatique",
            "sigle": "Ensimag",
            "statut": "public",
            "universite_de_rattachement_libelle_et_uai": "",
            "universite_de_rattachement_id_et_url_onisep": "",
            "boite_postale": "BP 72",
            "adresse": "681 rue de la Passerelle",
            "cp": "38402",
            "commune": "Saint-Martin-d'Hères",
            "commune_cog": "38421",
            "cedex": "Cedex",
            "telephone": "04 76 82 72 00",
            "arrondissement": "",
            "departement": "38 - Isère",
            "academie": "Grenoble",
            "region": "Auvergne-Rhône-Alpes",
            "region_cog": "84",
            "longitude_x": 5.76804,
            "latitude_y": 45.1935,
            "journees_portes_ouvertes": "le 18/11/2026 de 13h30 à 17h30",
            "url_et_id_onisep": f"{ONISEP}/etablissement/slug/ENS.{onisep_id}",
            **overrides,
        }

    return build


@pytest.fixture
def formation_record():
    """One row of the Onisep "formations initiales" file, with its real keys."""

    def build(onisep_id="9701", **overrides):
        return {
            "code_nsf": "314",
            "code_scolarite": "46E31401",
            "sigle_type_formation": "",
            "libelle_type_formation": "formation d'école spécialisée",
            "libelle_formation_principal": "assistant de comptabilité",
            "sigle_formation": "",
            "duree": "1 an",
            "niveau_de_sortie_indicatif": "bac ou équivalent",
            "code_rncp": "38506",
            "niveau_de_certification": "4",
            "libelle_niveau_de_certification": "niveau 4",
            "url_et_id_onisep": f"{ONISEP}/formation/slug/FOR.{onisep_id}",
            **overrides,
        }

    return build


@pytest.fixture
def formation_action_record():
    """One row of an Onisep "actions de formation" file, with its real keys."""

    def build(onisep_id="69395", formation_id="9701", school_id="14008", **overrides):
        return {
            "action_de_formation_af_identifiant_onisep": f"AF.{onisep_id}",
            "formation_for_libelle": "classe de 1re générale",
            "for_url_et_id_onisep": f"{ONISEP}/formation/slug/FOR.{formation_id}",
            "lieu_denseignement_ens_libelle": "Lycée privé polyvalent Saint-Joseph",
            "ens_url_et_id_onisep": f"{ONISEP}/etablissement/slug/ENS.{school_id}",
            "ens_code_uai": "0341523W",
            **overrides,
        }

    return build


@pytest.fixture
def carif_oref_record():
    """One record of the Carif-Oref apprenticeship catalogue, as the projection returns it."""

    def build(onisep_id="5978", **overrides):
        return {
            "onisep_url": f"{ONISEP}/formation/slug/FOR.{onisep_id}",
            "niveau": "5 (BTS, DEUST...)",
            "duree": "2",
            "intitule_rco": "BTS conception des processus de réalisation de produits",
            "rncp_details": {
                "nsf_code": "254",
                "type_certif": "Brevet de technicien supérieur",
                "code_type_certif": "BTS",
            },
            "etablissement_formateur_siret": "38855948600070",
            "etablissement_formateur_uai": "0681832X",
            "etablissement_gestionnaire_siret": "38855948600070",
            "etablissement_gestionnaire_uai": "0681832X",
            **overrides,
        }

    return build


@pytest.fixture
def myfuture_record():
    """One offer as both MyFuture endpoints return it."""

    def build(external_id="22NisRqehckrMvEu3", **overrides):
        return {
            "_id": external_id,
            "title": "Stage en électricité générale",
            "description": "<p>Explorez le métier d’électricien.</p>",
            "address": {
                "street": "CURATS, LD CANTIRAN",
                "postalCode": "32110",
                "departmentCode": "32",
                "inseeCode": "32094",
                "city": "Caupenne-d'Armagnac",
            },
            "coordinates": {"latitude": 43.7842826352, "longitude": -0.0711396072349},
            "owner_name": "Didier Ducom",
            "owner_logo": None,
            "createdAt": "2025-01-06T08:21:32.994Z",
            "updatedAt": "2025-03-11T13:56:31.694Z",
            "domains": ["électronique"],
            "subDomainKeys": ["electricite-electronique-robotiqueelectronique"],
            "domainKeys": ["electricite-electronique-robotique"],
            "internshipTypes": ["3eInternship"],
            "periods": [],
            "canonicalUrl": f"https://myfutu.re/internships/offers/{external_id}",
            **overrides,
        }

    return build


@pytest.fixture
def apec_record():
    """One offer of the Apec export, keyed by the names of its tags."""

    def build(external_id="179254673W", **overrides):
        return {
            "Reference_apec": external_id,
            "Date_parution": "11/08/2026 16:39:57",
            "Intitule": "Développeur BI F/H",
            "Oqa": "Non",
            "Nombre_postes": "1",
            "Type_contrat": "CDD",
            "Duree_contrat": "12",
            "Statut": "Agent de maîtrise / Technicien",
            "Niveau_experience": "Minimum 3 ans",
            "Salaire_affiche": "A partir de 38 k€ brut annuel",
            "JOB_fonction": "06F",
            "Libelle_fonction": "Maîtrise d'ouvrage et fonctionnel",
            "NAF_secteur": "4931Z",
            "Libelle_secteur": "TRANSPORTS URBAINS ET SUBURBAINS DE VOYAGEURS",
            "Texte_offre": '<p title="description_offre"><p>D&eacute;veloppeur BI</p></p>',
            "Nom_entreprise": "TRANSPORTS DE L'AGGLOMÉRATION",
            "Logo_entreprise": "/media_entreprise/804755/logo_B-HIVE_804755_1282656.png",
            "URL": (
                "https://www.apec.fr/candidat/recherche-emploi.html/emploi/detail-offre/"
                f"{external_id}?xtor=#at_medium=affiliate&at_campaign=Export_offres_techpourtoutes"
                "&at_type=partenaire_export"
            ),
            "Zone_deplacement": "Pas de déplacement",
            "COG_lieu": "75101",
            "Libelle_lieu": "PARIS 01",
            **overrides,
        }

    return build


@pytest.fixture
def apec_export():
    """The export Apec's SFTP server would serve today, listing these offers."""

    def build(*records):
        offers = "".join(
            "<Offre_emploi>"
            + "".join(f"<{tag}>{escape(text)}</{tag}>" for tag, text in record.items())
            + "</Offre_emploi>"
            for record in records
        )
        exported_at = f"{timezone.localtime():%d/%m/%Y %H:%M:%S}"
        return (
            f"<Export_offres><Export><Date_export>{exported_at}</Date_export></Export>"
            f"{offers}</Export_offres>"
        ).encode()

    return build


@pytest.fixture
def valid_pro_model_data():
    return {
        "civility": "Madame",
        "first_name": "Marie",
        "last_name": "Dupont",
        "email": "marie.dupont@example.com",
        "phone": "0612345678",
        "postal_code": "75011",
        "structure_type": "company",
        "job_title": "Développeuse backend",
        "structure_name": "Grande entreprise",
    }


@pytest.fixture
def inactive_user(db):
    user = User.objects.create_user(
        username="inactive@example.com",
        email="inactive@example.com",
        first_name="Inactive",
        last_name="User",
        is_active=False,
    )
    return user


@pytest.fixture
def discord_settings(settings):
    """The Discord app and server every Discord test talks to."""
    settings.DISCORD_CLIENT_ID = "client-id"
    settings.DISCORD_CLIENT_SECRET = "client-secret"
    settings.DISCORD_BOT_TOKEN = "bot-token"
    settings.DISCORD_GUILD_ID = "42"
    settings.DISCORD_TRAINING_AMBASSADOR_ROLE_ID = "777"
