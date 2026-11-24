from django.urls import path
from django.views.generic import RedirectView

from . import views

urlpatterns = [
    path("", views.program_home, name="program_home"),
    path(
        "page-d-accueil-techpourtoutes-992956/",
        RedirectView.as_view(pattern_name="program_home", permanent=True),
    ),
    path(
        "pour-s-inscrire-c-est-juste-ici-532220/",
        RedirectView.as_view(pattern_name="new_beneficiary_inscription_funnel", permanent=True),
    ),
    path(
        "techpourtoutes-c-est-quoi-596446/",
        RedirectView.as_view(pattern_name="program_home", permanent=True),
    ),
    path(
        "techpourtoutes-pour-qui-458112/",
        RedirectView.as_view(pattern_name="program_home", permanent=True),
    ),
    path(
        "les-metiers-du-numerique-300966/",
        RedirectView.as_view(pattern_name="program_home", permanent=True),
    ),
    path(
        "questions/",
        RedirectView.as_view(pattern_name="program_home", permanent=True),
    ),
    path(
        "inscription/", views.beneficiary_inscription_funnel, name="beneficiary_inscription_funnel"
    ),
    path(
        "inscription/new/",
        views.new_beneficiary_inscription_funnel,
        name="new_beneficiary_inscription_funnel",
    ),
    path("trouver-une-mentore/", views.new_mentoree, name="new_mentoree"),
    path("devenir-mentoree/", views.mentoring_funnel, name="mentoring_funnel"),
    path(
        "echanger-avec-une-etudiante/",
        views.new_training_ambassador_beneficiary,
        name="new_training_ambassador_beneficiary",
    ),
    path(
        "echanger-avec-une-etudiante/demande/",
        views.new_training_ambassador_request,
        name="new_training_ambassador_request",
    ),
    path(
        "echanger-avec-une-etudiante/demande/envoyer/",
        views.create_training_ambassador_request,
        name="create_training_ambassador_request",
    ),
    path(
        "devenir-ambassadrice/",
        views.new_training_ambassador_role,
        name="new_training_ambassador_role",
    ),
    path(
        "devenir-ambassadrice/enregistrer/",
        views.create_training_ambassador_role,
        name="create_training_ambassador_role",
    ),
    path(
        "inscription/passer/<str:step>/",
        views.show_skip_beneficiary_inscription_step_modal,
        name="show_skip_beneficiary_inscription_step_modal",
    ),
    path(
        "bientot-disponible/",
        views.new_upcoming_feature_notification,
        name="new_upcoming_feature_notification",
    ),
    path(
        "bientot-disponible/inscription/",
        views.create_upcoming_feature_notification,
        name="create_upcoming_feature_notification",
    ),
    path(
        "autorisation/<str:token>/",
        views.show_legal_representative_authorization,
        name="show_legal_representative_authorization",
    ),
    path(
        "autorisation/<str:token>/signer/",
        views.edit_legal_representative_authorization,
        name="edit_legal_representative_authorization",
    ),
    path(
        "autorisation/<str:token>/update/",
        views.update_legal_representative_authorization,
        name="update_legal_representative_authorization",
    ),
    path("rejoindre-le-discord/", views.new_discord_membership, name="new_discord_membership"),
    path(
        "rejoindre-le-discord/connexion/",
        views.create_discord_membership,
        name="create_discord_membership",
    ),
    path("rejoindre-les-makeuses/", views.index_makeuses, name="index_makeuses"),
    path(
        "rejoindre-les-makeuses/proposition/",
        views.new_makeuse_project_submission,
        name="new_makeuse_project_submission",
    ),
    path(
        "rejoindre-les-makeuses/proposition/envoyer/",
        views.create_makeuse_project_submission,
        name="create_makeuse_project_submission",
    ),
    path(
        "rejoindre-les-makeuses/projets/<slug:slug>/",
        views.show_makeuse_project,
        name="show_makeuse_project",
    ),
    path("evenements/", views.index_events, name="index_events"),
    path("mes-evenements/", views.index_beneficiary_events, name="index_beneficiary_events"),
    path(
        "evenements/<uuid:pk>/rejoindre-le-club/",
        views.create_saved_event_modal,
        name="create_saved_event_modal",
    ),
    path(
        "evenements/<uuid:pk>/enregistrer/",
        views.update_saved_event,
        name="update_saved_event",
    ),
    path(
        "evenements/<uuid:pk>/participer/",
        views.show_participation_modal,
        name="show_participation_modal",
    ),
    path(
        "evenements/<slug:slug>/",
        views.show_event,
        name="show_event",
    ),
    path("stages-alternances-emplois/", views.index_job_postings, name="index_job_postings"),
    path(
        "stages-alternances-emplois/notification/",
        views.create_job_posting_notification,
        name="create_job_posting_notification",
    ),
    path(
        "stages-alternances-emplois/<uuid:pk>/",
        views.show_job_posting,
        name="show_job_posting",
    ),
    path(
        "stages-alternances-emplois/<uuid:pk>/postuler/",
        views.show_job_posting_application_modal,
        name="show_job_posting_application_modal",
    ),
    path(
        "stages-alternances-emplois/<uuid:pk>/candidature/",
        views.create_clicked_job_posting,
        name="create_clicked_job_posting",
    ),
    path(
        "stages-alternances-emplois/<uuid:pk>/suivi/",
        views.update_clicked_job_posting,
        name="update_clicked_job_posting",
    ),
    path(
        "stages-alternances-emplois/<uuid:pk>/retirer-du-suivi/",
        views.destroy_clicked_job_posting_modal,
        name="destroy_clicked_job_posting_modal",
    ),
    path(
        "stages-alternances-emplois/<uuid:pk>/retirer-du-suivi/confirmer/",
        views.destroy_clicked_job_posting,
        name="destroy_clicked_job_posting",
    ),
    path(
        "stages-alternances-emplois/<uuid:pk>/rejoindre-le-club/",
        views.create_saved_job_posting_modal,
        name="create_saved_job_posting_modal",
    ),
    path(
        "stages-alternances-emplois/<uuid:pk>/enregistrer/",
        views.update_saved_job_posting,
        name="update_saved_job_posting",
    ),
    path(
        "stages-alternances-emplois/<uuid:pk>/retirer-des-favoris/",
        views.destroy_saved_job_posting_modal,
        name="destroy_saved_job_posting_modal",
    ),
    path(
        "stages-alternances-emplois/<uuid:pk>/retirer-des-favoris/confirmer/",
        views.destroy_saved_job_posting,
        name="destroy_saved_job_posting",
    ),
    path(
        "mes-opportunites/",
        views.index_beneficiary_job_postings,
        name="index_beneficiary_job_postings",
    ),
]
