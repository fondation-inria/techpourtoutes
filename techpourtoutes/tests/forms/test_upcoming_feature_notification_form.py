from techpourtoutes.forms import UpcomingFeatureNotificationForm


def test_upcoming_feature_notification_form_rejects_an_accented_email():
    form = UpcomingFeatureNotificationForm(data={"email": "romane@conseil-ia-numérique.fr"})

    assert not form.is_valid()
    assert form.errors["email"] == ["Une adresse mail ne peut pas contenir d'accent."]
