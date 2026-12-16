from techpourtoutes import urls_coalition, urls_common, urls_program

# Argument-free routes that no sitemap lists — neither the XML sitemap (for search engines)
# nor the HTML sitemap (the plan du site): none of them is a destination. What each sitemap
# excludes on top of these is decided, and explained, next to its own guard test.
NEVER_LISTED_URL_NAMES = {
    # HTMX partials
    "search_schools",
    "search_formations",
    "search_addresses",
    # Auth ("Mon compte" is the entry point)
    "login_request",
    "login_code",
    "login_to_jobirl",
    "destroy_session",
    # Signed-in area, reached from "Mon compte"
    "show_user",
    "show_user_info",
    "edit_user",
    "update_user",
    "update_user_communication",
    "show_user_email",
    "edit_user_email",
    "create_user_email_change",
    "create_user_email_code",
    "show_user_email_verification",
    "update_user_email",
    "show_beneficiary_legal_rep",
    "edit_beneficiary_legal_rep",
    "update_beneficiary_legal_rep",
    "new_training_experience",
    "create_training_experience",
    "destroy_user_modal",
    "edit_training_ambassador_missing_information_modal",
    "update_training_ambassador_missing_information",
    "destroy_user",
    "index_pro_events",
    "index_beneficiary_events",
    "index_beneficiary_job_postings",
    "new_event",
    "edit_pro_additional_information",
    "new_training_ambassador_request",
    "new_discord_membership",
    "new_discord_membership_modal",
    "create_discord_membership",
    "create_discord_terms_acceptance",
    "create_training_ambassador_request",
    "new_makeuse_project_submission",
    "create_makeuse_project_submission",
    "new_training_ambassador_role",
    # Form submission endpoints (their GET page is the one listed)
    "create_manifeste_signature",
    "create_upcoming_feature_notification",
    "create_job_posting_notification",
    "create_event",
    "create_event_image_upload",
    "update_event",
    "update_pro_additional_information",
    "create_training_ambassador_role",
    # Funnel steps (not entry points)
    "beneficiary_inscription_funnel",
    "new_beneficiary_inscription_funnel",
    "pro_inscription_funnel",
    "new_pro_inscription_funnel",
    "training_ambassador_inscription_funnel",
    "new_training_ambassador_inscription_funnel",
    "mentoring_funnel",
    "show_manifeste_signature",
    # Redirects
    "a_propos",
    "informations_legales",
}


def argument_free_url_names():
    return {
        pattern.name
        for module in (urls_program, urls_coalition, urls_common)
        for pattern in module.urlpatterns
        if pattern.name and not pattern.pattern.converters
    }
