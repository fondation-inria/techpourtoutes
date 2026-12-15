from django.urls import path
from django.views.generic import RedirectView

from . import views

urlpatterns = [
    # Account
    path("se-connecter/", views.login_request, name="login_request"),
    path("se-connecter/code/", views.login_code, name="login_code"),
    path("se-connecter/token/<str:token>/", views.login_verify, name="login_verify"),
    path("mon-compte/", views.show_account, name="show_account"),
    path(
        "rejoindre-le-discord/modale/",
        views.new_discord_membership_modal,
        name="new_discord_membership_modal",
    ),
    path(
        "rejoindre-le-discord/conditions/",
        views.create_discord_terms_acceptance,
        name="create_discord_terms_acceptance",
    ),
    path("rejoindre-le-discord/", views.new_discord_membership, name="new_discord_membership"),
    path(
        "rejoindre-le-discord/connexion/",
        views.create_discord_membership,
        name="create_discord_membership",
    ),
    path("mon-compte/profil/", views.show_user, name="show_user"),
    path("mon-compte/profil/infos/", views.show_user_info, name="show_user_info"),
    path("mon-compte/profil/modifier/", views.edit_user, name="edit_user"),
    path("mon-compte/profil/update/", views.update_user, name="update_user"),
    path(
        "mon-compte/profil/responsable-legal/infos/",
        views.show_beneficiary_legal_rep,
        name="show_beneficiary_legal_rep",
    ),
    path(
        "mon-compte/profil/responsable-legal/modifier/",
        views.edit_beneficiary_legal_rep,
        name="edit_beneficiary_legal_rep",
    ),
    path(
        "mon-compte/profil/responsable-legal/update/",
        views.update_beneficiary_legal_rep,
        name="update_beneficiary_legal_rep",
    ),
    path(
        "mon-compte/profil/communication/update/",
        views.update_user_communication,
        name="update_user_communication",
    ),
    path("mon-compte/mail/", views.show_user_email, name="show_user_email"),
    path("mon-compte/mail/changer/", views.edit_user_email, name="edit_user_email"),
    path(
        "mon-compte/mail/changer/demande/",
        views.create_user_email_change,
        name="create_user_email_change",
    ),
    path(
        "mon-compte/mail/verifier/",
        views.show_user_email_verification,
        name="show_user_email_verification",
    ),
    path("mon-compte/mail/valider/", views.update_user_email, name="update_user_email"),
    path(
        "mon-compte/mail/code/renvoyer/",
        views.create_user_email_code,
        name="create_user_email_code",
    ),
    path(
        "mon-compte/formations/ajouter/",
        views.new_training_experience,
        name="new_training_experience",
    ),
    path(
        "mon-compte/formations/create/",
        views.create_training_experience,
        name="create_training_experience",
    ),
    path(
        "mon-compte/formations/<uuid:pk>/",
        views.show_training_experience,
        name="show_training_experience",
    ),
    path(
        "mon-compte/formations/<uuid:pk>/modifier/",
        views.edit_training_experience,
        name="edit_training_experience",
    ),
    path(
        "mon-compte/formations/<uuid:pk>/update/",
        views.update_training_experience,
        name="update_training_experience",
    ),
    path(
        "mon-compte/formations/<uuid:pk>/supprimer/",
        views.destroy_training_experience,
        name="destroy_training_experience",
    ),
    path("se-deconnecter/", views.destroy_session, name="destroy_session"),
    path("mon-compte-mentorat/", views.login_to_jobirl, name="login_to_jobirl"),
    path(
        "mon-compte/profil/supprimer/confirmation/",
        views.destroy_user_modal,
        name="destroy_user_modal",
    ),
    path("mon-compte/profil/supprimer/", views.destroy_user, name="destroy_user"),
    path(
        "mon-compte/profil/informations-manquantes/",
        views.edit_training_ambassador_missing_information_modal,
        name="edit_training_ambassador_missing_information_modal",
    ),
    path(
        "mon-compte/profil/informations-manquantes/update/",
        views.update_training_ambassador_missing_information,
        name="update_training_ambassador_missing_information",
    ),
    path("recherche-etablissements/", views.search_schools, name="search_schools"),
    path("recherche-formations/", views.search_formations, name="search_formations"),
    path("recherche-adresses/", views.search_addresses, name="search_addresses"),
    # Static
    path("informations-legales/", views.informations_legales, name="informations_legales"),
    path("donnees-personnelles/", views.donnees_personnelles, name="donnees_personnelles"),
    path("conditions-generales/", views.conditions_generales, name="conditions_generales"),
    path("mentions-legales/", views.mentions_legales, name="mentions_legales"),
    path(
        "mentions-legales-044601/",
        RedirectView.as_view(pattern_name="mentions_legales", permanent=True),
    ),
    path("accessibilite/", views.accessibilite, name="accessibilite"),
    path("schema-pluriannuel-accessibilite/", views.schema_pluriannuel, name="schema_pluriannuel"),
    path("plan-du-site/", views.html_sitemap, name="html_sitemap"),
    path("a-propos/", views.a_propos, name="a_propos"),
    path("notre-manifeste/", views.notre_manifeste, name="notre_manifeste"),
    path(
        "rejoignez-l-equipe-621403/",
        RedirectView.as_view(pattern_name="notre_manifeste", permanent=True),
    ),
    path("qui-sommes-nous/", views.qui_sommes_nous, name="qui_sommes_nous"),
    path(
        "qui-sommes-nous-008851/",
        RedirectView.as_view(pattern_name="qui_sommes_nous", permanent=True),
    ),
    path(
        "pourquoi-nous-ecrivons-au-feminin/",
        views.pourquoi_nous_ecrivons_au_feminin,
        name="pourquoi_nous_ecrivons_au_feminin",
    ),
    path("contact/", views.contact, name="contact"),
    # Object storage stand-in, when none is configured
    path(
        "uploads-locaux/<str:storage_alias>/",
        views.create_local_upload,
        name="create_local_upload",
    ),
]
