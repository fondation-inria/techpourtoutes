import secrets
from urllib.parse import urlencode

from django.conf import settings
from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from waffle.decorators import waffle_switch

from ...decorators import approved_training_ambassador_required
from ...forms import DiscordTermsForm
from ...services.discord_api.check_guild_membership import CheckDiscordGuildMembership
from ...services.training_ambassador.join_discord_server import JoinDiscordServer

AUTHORIZE_URL = "https://discord.com/oauth2/authorize"
STATE_SESSION_KEY = "discord_oauth_state"


@waffle_switch("discord")
@approved_training_ambassador_required
def new_discord_membership_modal(request):
    return _render_modal(request, DiscordTermsForm())


@require_POST
@waffle_switch("discord")
@approved_training_ambassador_required
def create_discord_terms_acceptance(request):
    """She acknowledges Discord is a platform of its own: the date is kept on her account."""
    form = DiscordTermsForm(data=request.POST)
    if not form.is_valid():
        return _render_modal(request, form)
    request.user.discord_terms_accepted_at = timezone.now()
    request.user.save(update_fields=["discord_terms_accepted_at"])
    return HttpResponse(headers={"HX-Redirect": reverse("new_discord_membership")})


@waffle_switch("discord")
@approved_training_ambassador_required
def new_discord_membership(request):
    """One already on the server with her role goes straight to it: even spared the consent,
    Discord shows its screen. Any other goes through Discord, which adds her again should she
    have left it."""
    if request.user.discord_terms_accepted_at is None:
        messages.error(
            request, "Merci d'accepter les conditions avant de rejoindre le serveur Discord."
        )
        return redirect("show_account")
    if _is_on_the_server_with_her_role(request.user):
        return _open_the_server()
    request.session[STATE_SESSION_KEY] = state = secrets.token_urlsafe(32)
    query = {
        "client_id": settings.DISCORD_CLIENT_ID,
        "response_type": "code",
        "scope": "identify guilds.join",
        "redirect_uri": _redirect_uri(),
        "state": state,
    }
    if request.user.discord_user_id is not None:
        query["prompt"] = "none"
    return redirect(f"{AUTHORIZE_URL}?{urlencode(query)}")


@waffle_switch("discord")
@approved_training_ambassador_required
def create_discord_membership(request):
    """Discord's OAuth callback: a GET, since Discord sends her back here with a redirect."""
    if not _state_is_the_one_we_issued(request):
        messages.error(request, "Ce lien a expiré. Merci de recommencer depuis le bouton du site.")
        return redirect("show_account")
    if "code" not in request.GET:
        messages.info(request, "L'ajout au serveur Discord n'a pas été autorisé.")
        return redirect("show_account")
    result = JoinDiscordServer(
        user=request.user, code=request.GET["code"], redirect_uri=_redirect_uri()
    )
    if result.failure:
        for error in result.errors:
            messages.error(request, error)
        return redirect("show_account")
    return _open_the_server()


def _is_on_the_server_with_her_role(user):
    if user.discord_user_id is None:
        return False
    membership = CheckDiscordGuildMembership(user_id=user.discord_user_id)
    return membership.success and membership.member_with_role


def _open_the_server():
    return redirect(f"https://discord.com/channels/{settings.DISCORD_GUILD_ID}")


def _render_modal(request, form):
    return render(request, "account/partials/new_discord_membership_modal.html", {"form": form})


def _redirect_uri():
    """Discord only sends her back to an address registered in its developer portal."""
    return f"{settings.SITE_URL}{reverse('create_discord_membership')}"


def _state_is_the_one_we_issued(request):
    issued = request.session.pop(STATE_SESSION_KEY, None)
    return issued is not None and secrets.compare_digest(issued, request.GET.get("state", ""))
