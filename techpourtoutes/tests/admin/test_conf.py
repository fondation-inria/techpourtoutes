import importlib
from datetime import timedelta

import pytest
from django.test import override_settings
from django.urls import clear_url_caches, reverse
from django.utils import timezone

import conf.urls
from techpourtoutes.models import ManifesteSignature, Pro, TrainingAmbassador


@pytest.mark.django_db
def test_admin_mounts_at_configured_url(client):
    try:
        with override_settings(ADMIN_URL="secret-mgmt"):
            importlib.reload(conf.urls)
            clear_url_caches()
            # The configured path resolves (redirects to login); the default does not exist.
            assert client.get("/secret-mgmt/").status_code != 404
            assert client.get("/admin/").status_code == 404
    finally:
        importlib.reload(conf.urls)
        clear_url_caches()


@pytest.mark.django_db
def test_admin_requires_verified_otp_device(client, admin_pro):
    client.force_login(admin_pro)  # authenticated, but no verified second factor
    assert client.get(reverse("admin:index")).status_code == 302


@pytest.mark.django_db
def test_admin_accessible_with_verified_otp_device(verified_admin_client):
    assert verified_admin_client.get(reverse("admin:index")).status_code == 200


@pytest.mark.django_db
def test_app_index_counts_manifeste_signatures_from_the_page_the_pros_and_the_ambassadors(
    verified_admin_client, beneficiary, valid_pro_model_data, training_ambassador
):
    departed_pro = Pro(username=valid_pro_model_data["email"], **valid_pro_model_data)
    departed_pro.save()
    departed_pro.soft_delete()
    TrainingAmbassador(
        username="ada@example.com",
        email="ada@example.com",
        first_name="Ada",
        last_name="Lovelace",
        manifesto_signed_at=timezone.now(),
    ).save()
    ManifesteSignature.objects.all().delete()
    ManifesteSignature.objects.create()
    ManifesteSignature.objects.create()
    old = ManifesteSignature.objects.create()
    ManifesteSignature.objects.filter(pk=old.pk).update(
        created_at=timezone.now() - timedelta(days=31)
    )

    response = verified_admin_client.get(reverse("admin:app_list", args=["techpourtoutes"]))

    stats = response.context["manifeste_stats"]
    assert stats["total"] == {"label": "Signatures du manifeste", "total": 6, "recent": 5}
    assert stats["breakdown"] == [
        {"label": "Signatures sur la page", "total": 3, "recent": 2},
        {"label": "Inscriptions pro", "total": 2, "recent": 2},
        {"label": "Inscriptions ambassadrices étudiantes", "total": 1, "recent": 1},
    ]
    assert "Signatures du manifeste" in response.content.decode()


@pytest.mark.django_db
def test_admin_2fa_can_be_disabled_outside_debug(client, admin_pro):
    client.force_login(admin_pro)  # authenticated, no verified second factor
    with override_settings(DISABLE_ADMIN_2FA=True):
        assert client.get(reverse("admin:index")).status_code == 200
