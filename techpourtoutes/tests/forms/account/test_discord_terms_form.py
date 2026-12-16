from techpourtoutes.forms import DiscordTermsForm


def test_discord_terms_form_requires_her_to_tick_the_box():
    form = DiscordTermsForm(data={})

    assert form.errors == {
        "accepted": ["La case doit être cochée pour rejoindre le serveur Discord."]
    }


def test_discord_terms_form_accepts_the_box_ticked():
    assert DiscordTermsForm(data={"accepted": "on"}).is_valid()
