from django import forms


class DiscordTermsForm(forms.Form):
    accepted = forms.BooleanField(
        required=True,
        label=(
            "J'ai compris que Discord était une plateforme indépendante de TechPourToutes et que "
            "je pouvais quitter le serveur à tout moment."
        ),
        error_messages={"required": "La case doit être cochée pour rejoindre le serveur Discord."},
    )
