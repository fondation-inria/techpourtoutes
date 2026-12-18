# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Behavioral guidelines

### 1. Think before coding

Don't assume. Don't hide confusion. Surface tradeoffs. Before implementing:

- State your assumptions explicitly. If uncertain, ask.
- If multiple interpretations exist, present them — don't pick silently.
- If a simpler approach exists, say so. Push back when warranted.
- If something is unclear, stop. Name what's confusing. Ask.

### 2. Simplicity first

Minimum code that solves the problem. Nothing speculative.

- No features beyond what was asked.
- No abstractions for single-use code unless specifically asked for.
- No "flexibility" or "configurability" that wasn't requested.
- No error handling for impossible scenarios.
- If you write 200 lines and it could be 50, rewrite it.

Ask yourself: "Would a senior engineer say this is overcomplicated?" If yes, simplify.

### 3. Surgical changes

Touch only what you must. Clean up only your own mess.

- Don't "improve" adjacent code, comments, or formatting.
- Don't refactor things that aren't broken.
- Match existing style, even if you'd do it differently.
- If you notice unrelated dead code, mention it — don't delete it unless asked.
- Remove the imports, variables, functions, templates, tests and icons that YOUR changes made unused.

The test: every changed line should trace directly to the user's request.

### 4. Test-driven development

Write the failing test first. Always. For every feature, fix, or behaviour change:

1. Write a test that fails for the right reason — extend or edit an existing test if the behaviour fits there, create a new one only if it doesn't. Verify it fails before writing any implementation.
2. Write the minimum implementation to make it pass.
3. Run the full test suite to check for regressions.

Exceptions:

- Pure template/UI changes with no logic: state explicitly why no test is needed.
- Removing a behaviour: remove the tests that described it, and adjust the ones that relied on it in passing.

### 5. Goal-driven execution

Define success criteria. Loop until verified. Turn tasks into verifiable goals — "add validation" → "write tests for invalid inputs, then make them pass"; "fix the bug" → "write a test that reproduces it, then make it pass"; "refactor X" → "tests pass before and after". For multi-step tasks, state a brief plan:

1. [Step] → verify: [check]
2. [Step] → verify: [check]

### 6. Accessibility: RGAA 4

Every front-end change must comply with RGAA 4 as far as possible: keyboard reachability and visible focus, accessible names and descriptions, content shown on hover also shown on focus and tap, dismissable with Escape, contrast, no information carried by colour alone. When a criterion cannot be met, say so explicitly — which criterion, why, and what the alternative would cost — never leave it silent.

### 7. Git is the user's

Never touch the index or the history without an explicit instruction: no `git add`, `git rm`, `git mv`, `commit`, `push`, `stash`, `reset`, `checkout`, `restore`, `merge`, `rebase` or branch change. Delete, move and edit files with plain file operations, and leave every change unstaged for the user to review.

## Commands

Every make target wraps `uv`. Never run `python manage.py` without `uv run`.

```bash
make install    # first-time setup: DB, .env, deps, migrations, pre-commit hooks, seed
make sync       # install/update deps + run migrations
make run        # dev server with Tailwind watcher
make test       # whole suite with coverage, browser tests included, on every core (~1 min 15)
make test-fast  # no browser tests, no coverage, on every core (~40 s)
make lint       # ruff check
make format     # ruff format
make icons      # rebuild the SVG sprite — run it after any change in ui/svg_source/, commit the sprite
make seed       # seed DB with minimal dev data (idempotent)
```

Seed creates: one `Pro` with superuser role — `admin@techpourtoutes.io` / `admin` — one `Beneficiary` with a `TrainingExperience` — `beneficiary@techpourtoutes.io` / `beneficiary` — 19 approved upcoming `Event`s covering every subcategory but `OTHER`, so every card colour and the pagination show up (seeded again only once they are all past), and 32 `JobPosting`s: more than a page of higher-ed internships, a few apprenticeships, first jobs and troisième internships, none for the seconde tab. When `SEED_TEAM_EMAILS` is set (review apps), it replaces those two accounts with, for each address, an adult student, a minor pupil and an admin pro as `+etudiante` / `+lyceenne` / `+pro` aliases, the pro sharing `SEED_ADMIN_PASSWORD`; the events then belong to the first of these pros. Every login or email-change code is `FIXED_VERIFICATION_CODE` when set (`111111` in `.env.example`) — honoured only under `DEBUG`. It also imports the Onisep samples committed under `data/onisep/` (~100 coherent rows per file) rather than downloading the full datasets.
One file or one test: `uv run pytest <path>[::<test>] -q --no-cov` — coverage is in `addopts`, so drop it with `--no-cov` when iterating.

## Dependencies

Python dependencies are declared in `pyproject.toml` and locked in `uv.lock`. The npm packages only feed `npm run copy-assets`, which copies their files into `ui/static/`: bumping one in `package.json` changes nothing served until that script is run again and its output committed, in the same pull request.

`.github/dependabot.yml` follows `pyproject.toml` and must change with it, in the same change:

- A version ceiling in `pyproject.toml` (`psycopg2<2.9.13`) has its twin in the `ignore` list, so Dependabot never proposes what the ceiling forbids. Add, change or lift both together.
- The `python-patch` group leaves out, by name, the packages CI does not exercise for real (Celery runs eagerly, without a broker): their patches come on their own, for a closer review. A new dependency of that kind joins the list; a dependency removed from `pyproject.toml` leaves every list that names it.
- A new package ecosystem (a Dockerfile, another lockfile…) gets its own `updates` entry, with the same schedule and cooldown as the others.

## Architecture

Django 6 + PostgreSQL. Locale is French (fr-FR), timezone Europe/Paris.

**Key directories:**

- `conf/` — Django settings and root URLs
- `techpourtoutes/` — main Django app (views, models, services, templates, URLs, tests)
- `techpourtoutes/clients/` — thin HTTP client wrappers (httpx-based)
- `ui/` — design system app: cotton components, static files, SVG management

### Two sites in one

The same app serves two audiences. The program — the beneficiaries' site — lives at `/` (`urls_program.py`), the coalition — the pros' — under `/coalition/` (`urls_coalition.py`); `urls_common.py` holds what both share (auth, account, static pages, search). A page belongs to the coalition when its URL name is in `urls_coalition`: the `is_coalition_page` tag (`templatetags/coalition_page.py`) reads that to pick the sidebar and the favicon. The old `coalition.techpourtoutes.io` host is redirected onto `/coalition/…` by `middleware.coalition_host_redirect`. The two parts of the site are named `program` and `coalition` (`program_home` / `coalition_home`, `program_views`, `templates/program/` / `templates/coalition/`, `sidebar_program` / `sidebar_coalition`, the `-program` / `-coalition` icons and favicons), never after a role: a name saying `beneficiary` or `pro` speaks of the role or its resource (`Beneficiary`, `beneficiary_required`, `views/beneficiary/`, `index_beneficiary_events`…). The mails keep `techpourtoutes-logo-new-beneficiary.png` beside its `-program` copy: those already sent still point at it.

### Backend

**BaseModel:** all models inherit from `techpourtoutes/models/base.py`: UUID primary key, `created_at`/`updated_at`, and `full_clean()` called automatically on save.

**Core entities:**

- `User` — custom user model (`AUTH_USER_MODEL`), extends `AbstractUser` via `BaseModel`; carries the identity shared by both audiences (civility, birth date, phone, postal code, Jobirl ids, `manifesto_signed_at` — set when a pro signs up, or a training ambassador through her own funnel) and, as columns of its own table, every role: a flag (`is_pro`, `is_training_ambassador`, `is_beneficiary`) and the fields that go with it, gathered from one abstract mixin per role (`models/roles/`: `ProRole`, `TrainingAmbassadorRole`, `BeneficiaryRole`). An account may hold several roles, or none. Only a pro proposes events (`pro_required`); a training ambassador has no structure, her parcours names her school. The site says « tu » to a beneficiary only, by `is_beneficiary`, and speaks to anybody else as to the coalition (« vous », its sidebar and favicon, the sender of her mails): a pro, a training ambassador who is not also a beneficiary. The `politeness` tag reads `is_beneficiary` from the context (mails, the account pages through `_role_flags`) or else on `request.user`; the profile with a structure stays the pro's, by `is_pro`. « Mon compte » (`account/show_account.html`) shows the cards of each role she holds. `has_training_path` — a beneficiary or a training ambassador — gives the profile its parcours, year by year; a pro has none. Test a role by its flag, **never** with `isinstance(user, Pro)`: an instance is of the class it was loaded through, and `request.user` or `event.created_by` is always a `User`. Role fields and methods live on `User`, so `request.user.engagements` needs no reload. Passwordless: the login is a 6-digit code mailed by `issue_login_code()` (15 min, limited attempts) and checked by `consume_login_code()`. A one-hour magic link (`issue_login_token()` / `consume_login_token()`, route `login_verify`) only survives in the mail asking a pro to modify her event. Auth views live in `views/auth_views.py`. `soft_delete()` anonymises rather than deletes.
- `Pro` — proxy of `User`: `Pro.objects` holds the active accounts with `is_pro`, `Pro.all_objects` the deactivated ones too; creating one sets the flag and an unusable password. Its fields, from `ProRole`: `structure_type` (`Pro.StructureType`; `Pro.WITHOUT_STRUCTURE` lists the retired and jobless answers, who have no structure name), `structure_name`, `structure_school` (the `School` she picked in the catalogue, `SET_NULL`; only set when a form names her structure — `StructureFormMixin`, the workshop screen — so a pro who never picked one has none), `job_title` and `engagements` (an array of `Pro.Engagement`).
- `TrainingAmbassador` — proxy of `User`, with managers like `Pro`'s on `is_training_ambassador`: a student of a partner school, never a pro. She becomes one three ways, each ending with the team told (`ConsortiumMailer.training_ambassador_signed_up`, linking her admin page) and her welcome mail (`TrainingAmbassadorMailer.welcome`, the webinar at `TRAINING_AMBASSADOR_WEBINAR_URL`): the last screen of the beneficiary funnel, the signed-in screen `new_training_ambassador_role`, or her own funnel (see below). Each makes a request: she holds the role from then on, whatever the team decides, and `training_ambassador_status` says what became of it — pending, then approved or rejected in the admin, where her « Ambassadorat étudiant » section only writes it, with Valider and Refuser under a pending request — a superuser gets a button per status, whatever the current one —: submit buttons of the change form, like an event's, so a decision saves whatever else was edited, then goes through `ModerateTrainingAmbassador`, which mails her the decision — taken on the status she was seen with, rechecked under a row lock, so that of two members of the team deciding at once only the first is applied and mailed. The list offers Valider and Refuser on each pending request, posting to `decide` from within its own form. Only `is_approved_training_ambassador` gives what the role leads to — the Discord card, the Brevo list —; the flag alone still decides her register and her parcours. « Mon compte » shows one of four cards: the offer, the webinar while pending, the Discord once approved, the outcome once rejected — with a link to apply again when she may. Migration 0094 approved those signed up before the requests. `may_become_training_ambassador` — no pro, no ambassador unless her request was rejected, whose `partner_school_training` (her higher-ed training of this school year at a `training_ambassador_eligible` school) exists; the signed-in screen alone also requires a beneficiary or a rejected ambassador, and speaks to each in her register (`politeness`, which the beneficiary funnel, its visitor still anonymous, sets to « tu » through `is_beneficiary`) — decides the second: the button of `new_training_ambassador` (shown disabled with its reason to anyone else signed in: a pro, an ambassador already or awaiting a decision, a beneficiary of another school; `utils/training_ambassador_refusal.refusal_reason`, which the signed-in screen also tells whoever reaches it), the card of « Mon compte », and `SignUpAsTrainingAmbassador` (`services/training_ambassador/`), which alone refuses; asked no manifesto on the way, she leaves it unsigned. The ones made from pros by migration 0091 left their structure behind and gave no birth date: `must_complete_her_profile` loads, on every page (`layout/partials/training_ambassador_missing_information.html`), a blocking modal (`<c-components.modal :blocking="True">`, deaf to Escape) asking for it and for the level of her last parcours (`TrainingAmbassadorMissingInformationForm`); a girl of 15 to 25 then becomes a beneficiary too (`qualifies_as_beneficiary`).
- `Beneficiary` — proxy of `User`, with managers like `Pro`'s on `is_beneficiary`; creating one sets the flag, an unusable password and the civility Madame. Her `birth_date` (always given at sign-up, nullable only because `soft_delete()` blanks it) is on `User`; `BeneficiaryRole` adds `has_requested_training_ambassador` and the removal modals she skips. The legal representative asked of a minor joining the mentoring is its own model.
- `School` — every établissement referenced by Onisep, secondary and higher-ed alike (~20 000). Identified by `onisep_id`; `uai` and `siret` are **not** unique in the source. Two independent flags (`secondary`, `higher_ed`) say which file(s) it came from — ~4 000 are in both — plus `training_ambassador_eligible` for the training ambassador list. Search relies on the accent-free `name_normalized` / `acronym_normalized`.
- `Formation` — a diploma or curriculum as referenced by Onisep (~5 900), independent of where it is taught. `exit_level` uses the shared `Level` enum. Its `secondary`/`higher_ed` flags are derived one hop away: from the scope (`lycee`/`superieur`) of the `FormationAction` rows linking to it, not from the formation's own Onisep file.
- `FormationAction` — the through model linking a `Formation` to a `School` (~70 700). Onisep gives each link its own id, and the same pair can carry several, so only `onisep_id` is unique.
- `TrainingExperience` — one parcours, i.e. one school year of one user. `school` and `formation` are nullable because the catalogue does not hold everything: what the user typed then lands in `out_of_scope_school_name` / `out_of_scope_formation_name`. A `CheckConstraint` per side enforces **exactly one** of the two, so `school_label` / `formation_label` always have something to display. Writing one side blanks the other (`TrainingExperienceFormMixin.save_training`).
- `Level` (`models/level.py`) — the study levels shared by `TrainingExperience` and `Formation.exit_level`. `TrainingExperience.LEVELS` is the subset the beneficiary funnel offers; the extra members (CAP, bac +6 to +9) only describe imported formations.
- `WorkshopRequest` — one row per workshop type requested by a `Pro`, with an optional shared remark.
- `Event` — one event submitted by a `Pro`, moderated in the admin (`status` pending / approved / rejected, tracked by `HistoricalRecords`). `subcategory` holds either a `Subcategory` value or the free text typed when none fits, so `category` is not a column: it is derived through the `SUBCATEGORIES` map — free text lands where `OTHER` does — and drives `category_color`, the colour of the card. A `CheckConstraint` enforces that an event ends after it starts. Open houses imported from Onisep are the events with a `school` and no `created_by` (`school_open_houses()`, `is_school_open_house`). The import, the moderation and the admin recognise them by this rule alone, so an event a pro publishes at a school is never mistaken for one. Since an event may lack an author, `is_organized_by` and `visible_to` check that the visitor is signed in, an anonymous one having no id either. An event has both hours or none (`event_has_both_hours_or_none`): an imported one may come without, the pro's form always asks for them. Without hours, it ends with its last day — `_ENDS_AT` and `has_ended` alike — and its page and mails give only its dates. Dates and times are wall-clock values read in the event's `time_zone` (`utils/time_zones.py`, Paris by default and never displayed, otherwise named through `time_zone_label`): the pro may pick one next to the dates; left on Paris, `Event.clean` swaps it for `default_time_zone`, the one of its postal code for a physical event. `EventQuerySet` composes `approved()`, `upcoming()` (one that has started but not ended is still to come), `past()`, `in_category()` / `in_subcategory()`, `visible_to()` and `moderated_by()`.
- `SavedEvent` — one event a `Beneficiary` put aside, unique per pair. `SavedEvent.objects.toggle(event=…, beneficiary=…)` deletes the row or creates it, and returns whether the event is now saved.
- `SavedJobPosting` / `ClickedJobPosting` — one `JobPosting` a `Beneficiary` put aside, or clicked, unique per pair; both go with the offer when an import deletes it. Both have `objects.toggle(job_posting=…, beneficiary=…)`, which works like `SavedEvent`'s.
- `MakeuseProject` — one project showcased on `index_makeuses`, entered by the team in the admin. Its `category` is a closed choice that drives `category_color`, the colour of its card and detail page; `project_type` is free text, only the label of its badge. Its slug, like `Event`'s, comes from `SlugFromTitleMixin` (`models/mixins/`): derived from the title on the first save, then never moved. `show_makeuse_project` and `show_event` share `_back_to_listing`, which keeps the listing page the visitor came from. It may belong to a `Beneficiary` (`on_delete=CASCADE`, and `Beneficiary.soft_delete()` deletes her projects too: her name, parcours and hobbies are on show). `creator_name` / `contact_email` override what her account says; without a beneficiary, `clean()` requires them. Templates read `creator_label` / `contact_label`, never the columns. Its image is uploaded from the admin straight to the bucket, like the events': `ImageUploadWidget` (`admin/fields.py`) loads `ui/static/js/admin_image_upload.js` — the funnel component's shrink-and-send logic, rewritten without Alpine — and `MakeuseProjectAdmin.get_urls()` adds the signing view.
- `JobPosting` — one internship, apprenticeship or job offer mirrored from a partner (`source`), unique per `(source, external_id)`. `domains` is an array: one offer can span several sub-domains. Only the MyFuture import writes it so far.

**Relationships:**

- `Pro`, `TrainingAmbassador` and `Beneficiary` are proxies of `User`: one row per person, whatever her roles. Every foreign key below points at `User`, with `limit_choices_to` the role's flag — `Event.created_by` takes a pro only; the views keep the guard (`pro_required` / `beneficiary_required`).
- `WorkshopRequest` belongs to a pro (`pro.workshop_requests`); `Event` too (`pro.events`).
- `Formation` and `School` are many-to-many through `FormationAction` (`formation.schools`, `school.formations`).
- `TrainingExperience` points at a single `School` with `on_delete=SET_NULL`, so re-importing never destroys a user's parcours.
- `Event` and `Beneficiary` are many-to-many through `SavedEvent` (`event.saved_by`, `beneficiary.saved_events`).
- `JobPosting` and `Beneficiary` are many-to-many twice: through `SavedJobPosting` (`job_posting.saved_by`, `beneficiary.saved_job_postings`) and through `ClickedJobPosting` (`job_posting.clicked_by`, `beneficiary.clicked_job_postings`).

**Onisep imports:** `import_schools_and_formations` is the master command — it chains the school, formation, action, Carif-Oref, ambassador-flag, recommendation-flag and open-house steps in that order. A school is `recommended` when it is in `data/onisep/recommended_school_onisep_ids.csv` or teaches a formation of `recommended_formation_onisep_ids.csv`. The open-house step (`ImportSchoolOpenHouses`) reads the Onisep wording kept in `School.open_house_label` through `utils/open_houses.parse_open_houses` and turns each upcoming, in-person open house of a recommended school into an approved `Event` without author, found back by `(school, start_date)`: Onisep is the source of truth, so an upcoming one it no longer lists is deleted, and every field follows it but the status — only a new open house is approved, so a rejection made in the admin stands. A rejected one is never deleted, so that it is found again if Onisep lists it again. Its link is the one after « voir », or else `School.website`, which only the formation actions carry, so their import writes it; the event page offers it through the same « Participer » button as a registration, worded for an event that needs none, and links it from the sentence crediting Onisep that `show_event` writes under the description (`external_link`, `templatetags/links.py`) — the description itself holds no link. It runs with `--if-empty --sample` in the Procfile `postdeploy` (a fresh review app gets the committed samples, already-populated staging/prod are a no-op), and monthly through `cron.json` (Scalingo scheduler) with `--async` — that pass is the real import.

The work is split across three layers of services, and the commands own none of it:

- `services/onisep_api/fetch_{schools,formations,formation_actions}.py` — the only code that hits the network. Each holds its own Onisep dataset ids and goes through `OnisepApiBaseService.request()` (`clients/onisep.py`, no API key).
- `services/<domain>/import_*.py` — the only code that decides where records come from: a committed sample (`--sample`) or a download. Sample filenames are derived from the périmètre (`{prefix}_{scope}_sample.csv`), read through `utils/onisep.read_onisep_csv`. Sample headers are the Onisep JSON keys, so both paths run the same mapping code.
- `services/<domain>/upsert_*.py` — mapping and `bulk_create(update_conflicts=True)`. That bypasses `save()` — hence the `*_normalized` columns computed in the mapper — and each scope excludes the other's flags from `update_fields` so a school listed in both files keeps both.

`--sample` says *which data*, `--async` says *where it runs*. With `--async` the master command enqueues a Celery `chain` of one task per step (`tasks/import_onisep_*.py`), so a transient Onisep failure is retried and a definitive one reaches Sentry through `CeleryIntegration`. `--if-empty` is rejected in that mode: the sub-commands are bypassed, so nobody carries the guard. On the synchronous path the commands log at ERROR before raising `CommandError`, which Django turns into `sys.exit()` — invisible to Sentry otherwise.

**MyFuture imports:** `import_myfuture_job_postings` mirrors the offers of the sub-domains listed in `utils/myfuture.SUB_DOMAINS`, nightly through `cron.json` with `--async` — a no-op unless `SCHEDULED_IMPORTS_ENABLED`, on in production only, since the cron runs on every app. It runs with `--if-empty --sample` in the Procfile `postdeploy`: a fresh review app gets the offers committed under `data/myfuture/`, read without calling MyFuture — none lists a period, so none ever expires. Staging got its full import once, by hand. `FetchMyFutureJobPostings` (`services/myfuture_api/`, bearer `MYFUTURE_API_KEY`) walks `/offers` then `/internships` — same parameters — 1000 at a time, deduplicated by `_id`, writing each page to a temporary file, one JSON offer per line, that the upsert then reads one offer at a time. Both job posting imports work that way, the Apec one on its downloaded export, and write through `utils/job_posting.upsert_in_batches` in one transaction: the worker never holds more than a page or a batch. `UpsertMyFutureJobPostings` (`services/job_posting/`) maps each `internshipType` onto a `JobPosting.Category` (`miniInternship`, `visit` and `highSchoolInternship`, the lycée pro's PFMP, fit none), skips an offer left without a category, a city or a period still to come (most list none, and never expire), sanitises the description with `nh3`, then deletes the MyFuture offers it was not handed — which is why nothing is written unless every page came back.

**Service objects:** inherit from `BaseService` (`services/base.py`). Implement `perform(**kwargs)`; call `self.fail("message")` to signal failure. Check `result.success` / `result.failure` and `result.errors` at the call site. A failure also carries an `ErrorKind` (`PERMANENT` by default, `TRANSIENT` when the same call could succeed later), read through `result.failed_with_transient_error`. `fail_with_errors(result)` relays another service's failure — its messages and its kind — which is how an orchestrator stays a plain `BaseService`.

They are filed in two kinds of package: one per external API (`brevo_api/`, `carif_oref_api/`, `geoplateforme_api/`, `jobirl_api/`, `myfuture_api/`, `n8n_api/`, `onisep_api/`) holding only the code that talks to it, and one per model or business domain (`account/`, `beneficiary/`, `contact/`, `event/`, `formation/`, `formation_action/`, `job_posting/`, `pro/`, `school/`, `storage/`, `training_ambassador/`) for everything else — including orchestrators that call an API service. Only `base.py` and `base_api.py` sit at the root.

**`BaseApiService`** (`services/base_api.py`) extends `BaseService` for the services that actually talk to an external API, and for those only — an orchestrator that merely relays their failure (`ImportSchools`, `SyncBrevoContact`, `UpsertManifesteSignatory`…) stays a `BaseService`. Subclasses set `status_code` / `network_error` from the response and then fail as usual: the kind is never declared by hand, it is derived from what came back (no answer, 429, 5xx ⇒ `TRANSIENT`). The service says what the failure *was*; the Celery task decides what to do with it, through `raise_failure(result)` (`tasks/_retry.py`), which picks between `TransientError` and `RuntimeError`.

**Mailers:** `techpourtoutes/mailers/`, one `BaseMailer` subclass per module (`AccountMailer`, `AuthMailer`, `BeneficiaryMailer`, `ConsortiumMailer`, `PerfectibleMailer`, `ProMailer`, `TrainingAmbassadorMailer`). Each `@classmethod` calls `send_mail`, which renders the `.txt` + `.html` pair named after **the calling method**, in the folder named after the class, in snake_case (`ProMailer.welcome` → `emails/pro/welcome.{txt,html}`, `TrainingAmbassadorMailer.welcome` → `emails/training_ambassador/welcome.{txt,html}`). Every subject carries `EMAIL_SUBJECT_PREFIX`, derived at boot from Scalingo's `$APP` by `utils/environment.email_subject_prefix`: `[staging] ` on staging, `[pr-320] ` on a review app, nothing in production or in local dev.

**Structure-type teams:** `utils/structure_type_teams.py` holds the one map from a pro's `structure_type` to the team following it, each a `COALITION_*_RECIPIENTS` list from the environment (company, retired and jobless share the work ambassadors'). `recipients_for` says whom `ConsortiumMailer` tells about a structure engagement (`mobilize_structure`, `other`) and about a new or updated event; a type never given falls back to `agir@techpourtoutes.io`. `structure_types_followed_by` reads the map the other way for `EventQuerySet.moderated_by(user)`, the one rule of who moderates what: a moderator only gets the events of the pros whose team holds her address, superusers get them all — those of a pro without a type included. The schools' open houses have no author to follow: `moderates_school_open_houses` gives them to the training ambassador team, which may change their status in the admin — approved or rejected only, since they are published on import and never await a decision. `EventAdmin.get_queryset` and `visible_to` (a pending event's public page) both go through it. The same team decides on the requests to become a training ambassador (`moderates_training_ambassadors`): `TrainingAmbassadorAdmin` opens to her and the superusers only, and only her status may be changed there by a Chargée de mission. Since an event's team follows its author's type, `new_event` and `edit_event` first send a pro without one to `edit_pro_additional_information` (`pro_required`), which then goes on to `next`.

**Jobirl integration:** external mentoring platform. Services live in `services/jobirl_api/`. Use `JobirlApiBaseService` (extends `BaseApiService`) — it wraps `JobirlClient` (`clients/jobirl.py`) and exposes `result.jobirl_response_body` (the `datas` key of the response) on success. A mentor's `situation_pro` is derived from her `structure_type`.

**n8n workshop notifications:** workshop requests notify Latitudes through `NotifyWorkshopRequest` (`services/n8n_api/`), over `LatitudesN8nClient` (`clients/n8n.py`); webhook URL and basic auth come from the `N8N_WORKSHOP_WEBHOOK_*` settings. Calls run through the Celery task `notify_workshop_request_task`, which retries transient failures via `tasks/_retry.py`.

**Brevo contact sync:** gated globally by `settings.BREVO_SYNC_ENABLED` (default `False` — off in local/dev, on in prod) and per instance by `User.brevo_sync_enabled`. `signals.connect_brevo_sync(model_cls)`, called for `User` and each of its proxies in `apps.py` — a signal's sender is the class the instance was loaded through — connects `post_save` (upsert) and `pre_delete` (delete) handlers, which schedule Celery tasks on `transaction.on_commit` when both flags are on, for an account holding a role. A save given `update_fields` never syncs: those are bookkeeping (a login code, `last_login`), so a field Brevo holds is saved whole. One contact per account, whose `ext_id` is its pk, in the list of each role she holds and typed by all of them (`_ROLES` in `services/brevo_api/mappings.py`, where a training ambassador only counts once approved); an account leaving the last of those lists has her contact deleted, which `_before_user_saved` tells from one that never had any by reading her roles on file; her attributes are the same whatever her roles (`FIELDS`), a field she left empty sent empty. The tasks call `UpsertBrevoContact` / `DeleteBrevoContact` (`services/brevo_api/`) over `BrevoClient` (`clients/brevo.py`); `SyncBrevoContact` then takes the contact out of the lists of the roles she does not hold (`RemoveBrevoContactFromLists`), which is how leaving a role reaches Brevo, and `DeleteBrevoContact`, handed every role's list (`brevo_role_list_ids`) since her contact may still be in that of a role she left unbeknownst to Brevo, only deletes a contact no other list holds; `sync_training_ambassadors_to_brevo`, run once after migration 0091 is deployed, takes the pros it made training ambassadors out of the pro list; a choice field is sent as the list of its labels (`BREVO_MULTIPLE_CHOICE_FIELDS`), so the Brevo attribute must be a multiple choice with those very labels.

**Async tasks (Celery):** app in `conf/celery.py`, broker Redis (`REDIS_URL`). Set `CELERY_TASK_ALWAYS_EAGER=True` to run tasks without a worker; the root `conftest.py` does so for the whole suite and mocks the Brevo SDK — no Brevo/Redis access from tests. A task whose worker process dies mid-run (out of memory, say) cannot report itself: `signals._report_lost_task` hears the `WorkerLostError` in the worker's main process and sends Sentry one issue per task.

**Feature switches:** `django-waffle`. A switch is created by a data migration, gates views with `@waffle_switch` and templates with `{% switch %}`, and is forced in tests with `override_switch`. On a review app, `/deploy-review-app ACTIVE_SWITCHES=a,b` turns switches on (`review-app.yml`). Once a feature is out for everyone, remove the switch, the code of its "off" branch, and the switch row through a migration. One exception, `discord`, created on, is never removed: turned off, it closes the way to the training ambassadors' Discord server should Discord or its bot fail, the card of « Mon compte » telling her the server is momentarily unavailable; leaving the server — a lost approval, a deactivated or deleted account — never depends on it.

**Forms:** plain `forms.Form` with a manual `save()`, not `ModelForm` (the admin aside). Preferred because forms rarely map 1:1 to a model (several models, or fields like `terms_accepted` that belong to none).

**Views:** function-based views only.

**View naming:** `<action>_<resource>`, where the action is the Rails REST verb — `index`, `show`, `new`, `create`, `edit`, `update`, `destroy`: `index_events`, `show_training_experience`, `edit_user`, `destroy_training_experience`. Two extra actions cover what REST has no single word for:

- `upsert_<resource>` — one view that both creates and updates.
- `show_<resource>_form` — one view that renders both the `new` and the `edit` form.

The URL name matches the view name, so `reverse()` and the function are one word apart.

**One route, one view.** Two `path()` entries never share a function, and no view branches on `request.method`: a form is two routes, `edit_user` (GET) rendering it and `update_user` (POST) saving it, `new_event` (GET) and `create_event` (POST) likewise. What the pair has in common goes into a private helper — `new_training_experience` and `create_training_experience` both call `_render_training_experience_form`.

Endpoints serving a partial name the partial as their resource: `destroy_user_modal`, `show_skip_beneficiary_inscription_step_modal`.

Exceptions are rare — static pages (`static_views`, `program_home`…), `search_views`, `robots_views`, the `login_*` views, the funnels (`beneficiary_inscription_funnel`, `pro_inscription_funnel`, `training_ambassador_inscription_funnel`). Think thoroughly before diverging from the convention, and always say so.

An OAuth flow like the Discord one keeps the REST names: `new_discord_membership` (GET) sends her to Discord's consent screen, which stands for the form, and `create_discord_membership` is the callback receiving its answer — a `create` although a GET, since Discord sends her back with a redirect.

**Templates take the name of the view that renders them** — and when a route was split in two, that is always the GET half: `edit_training_experience` and `update_training_experience` both render `account/partials/edit_training_experience.html`. Modals follow the rule too (`destroy_user_modal.html`). The partials a view merely composes into its page are named for what they show (`account/partials/show_username.html`).

**Inscription funnel:** `beneficiary_inscription_funnel` keeps the answers in the session, never in the browser, through the shared `utils/funnel.py`: `FunnelSteps` says which screens follow which (optional ones shown only when an answer asks for them), `FunnelSession` stores each screen's answers under one session key, forgotten after an hour without activity. The same module holds what the funnels' views do alike: `StepInterrupt`, the `form_validator` of a screen that only checks its form, `validate_steps` before the account is created; their code screen sends and checks the code as the login does, through `utils/login_code.py` (`send_login_code`, `log_in_with_code`). Each funnel keeps its own screens, wording and landing. Every POST carries its own screen only; it is validated against `answers_with(step, posted)` and saved only once valid, and the GET renders the step she reached directly. Changing her study status forgets the training screen's answers (`forget_step`), which would prefill fields that no longer fit. A screen is only accepted once every active screen before it is saved: otherwise the funnel expired or was started over from another tab, and she is sent to the first missing screen with a message saying so. Every link into the funnel goes through `new_beneficiary_inscription_funnel` (`/inscription/new/`), which starts over, records what she came for (`wants_mentor`, `wants_training_ambassador`, `saved_event`) and redirects to `beneficiary_inscription_funnel` (`/inscription/`): reloading that URL resumes, coming back through a button starts afresh. Creating the account re-binds every form from the session — the safety net for an answer gone stale meanwhile — then clears it, as do the dead-ends. A higher-ed student (not a pupil nor a graduate) whose training is at a partner school is then offered the ambassadorship, `training_ambassador`, a screen outside `FunnelSteps`: `may_become_training_ambassador` is settled once, when her training is saved, since it takes a query. Her account is created first, as she joins the club, so that leaving that screen loses nothing: the funnel then only keeps her pk and what the code screen carries, the screen offers no way back, and taking the ambassadorship (`SignUpAsTrainingAmbassador`) or skipping it leads to the code screen. That screen describes the ambassadorship in the right-hand column instead of the illustration: every step swapped in carries that column out of band (`partials/inscription/step.html` around the step, `aside.html`), and on small screens the same card (`training_ambassador_description.html`, a `<c-components.card>` made `collapsible`), open, below the form, its title folding it.

**Pro inscription funnel:** `pro_inscription_funnel` (`/coalition/inscription/`, entered through `new_pro_inscription_funnel?engagement=…`, which pre-checks that engagement) runs on the same `utils/funnel.py`. Its optional screens are shown by predicates over the chosen engagements (`FunnelSteps.optional` accepts a callable): `workshop_request` for its own engagement, `additional_information` for any other — events only count when chosen alone. `events` and `other` are offered alongside the engagements without being `Pro.Engagement`s: the first, chosen alone, sends her to `index_pro_events` after the code, the second's message is mailed to the team and never stored. `ProAdditionalInformationForm` takes the workshop answers: when she works at that school, it neither asks again nor lets her change what the workshop screen already said. The checkboxes are kept whole through `FunnelSession(multiple=…)`, and the workshop form carries a `workshop` prefix, since every screen's answers land in one merged dict. `CreatePro` writes the pro and every engagement's side effects; the welcome mail carries the login code.

**Training ambassador inscription funnel:** `training_ambassador_inscription_funnel` (`/coalition/devenir-ambassadrice-etudiante/inscription/`, entered through `new_training_ambassador_inscription_funnel`) runs on the same `utils/funnel.py`, in « vous », like the pros': email and identity are theirs (`CoalitionEmailForm`, `CoalitionIdentityForm`), then her studies (`TrainingAmbassadorStudiesForm`, the beneficiaries' higher-ed training form in « vous »): birth date, her higher-ed level, school and formation searched in the whole higher-ed catalogue with their free-text fallbacks, an optional phone. Whether her school is a partner (`at_a_partner_school`) is only judged once the screen is valid: a school that is not, or one typed as free text, leads to a dead end (`steps/partner_school_missing.html`, its back returning to her studies) — offering, to a girl who `qualifies_as_beneficiary`, a button to join the program instead: the `program` action creates her a beneficiary through `UpsertBeneficiary`, with the studies she gave, and hands her over to the beneficiaries' code screen. `CreateTrainingAmbassador` writes her account and her training; a girl of 15 to 25 (`qualifies_as_beneficiary`) joins the club too and gets its welcome mail. Her screens say « vous » until she is logged in, the code screen included: anyone may post any address there, and must not learn from its register whether it is a beneficiary's. Only the welcome modal of the coalition on « Mon compte » (`show_welcome_modal == "training_ambassador"`, as after `new_training_ambassador_role`) says « tu » once she joined the club. An existing account is sent to the login, then to `new_training_ambassador_role`, which tells whether she may take it: the same way for every account, since anyone may post any address and must not learn from where it leads whether she may.

**Adding an engagement:** a button asks `pro_engagement_action` (`templatetags/pro_engagements.py`, whose docstring holds the button to copy) whether to link to `new_pro_engagement`, post straight to `create_pro_engagement` — nothing left to give — send a mentor to her mentoring space, show it disabled with the reason as a tooltip (a beneficiary, a training ambassador, a pro who may not take it on), or show nothing (an engagement already taken on, but sponsorship and workshops which may be given again; `mobilize_structure` once signed in). `new_pro_engagement` sends a visitor to the inscription funnel and shows a pro the one screen she still has to answer (`utils/pro_engagement_screens.screen_for`); `ProAdditionalInformationForm(pro=…)` only asks what her profile lacks, the rest waiting in `form.known`. Eligibility lives in `CheckProEngagementEligibility` alone: `AddProEngagement` runs it first, the views never do. A failure sends her back to `next`, the page she clicked from, kept only when it is on the site. `CreatePro` and `AddProEngagement` share `ProEngagementMixin`.

**Workshop request flow:** the `workshop_request` screen (`ProWorkshopRequestForm`), in the pro inscription funnel or through `new_pro_engagement`, gives the pro the `workshops` engagement; `ProEngagementMixin` persists one `WorkshopRequest` per selected workshop type and enqueues the n8n notification task. The form posts the chosen school's id (`school_id`) and exposes the `School` as `form.school`: it becomes the pro's `structure_school` when she works there, and its **UAI** is handed to the task alongside the workshop types, reaching Latitudes as `identifiant_etablissement`.

**Events listing:** `index_events` lists the approved upcoming events, `EVENTS_PER_PAGE` at a time. Whether the visitor already bookmarked an event is annotated on the queryset (`Exists`), never fetched per card, so the page costs the same number of queries whatever the number of events. Who gets which bookmark is decided once, by `_bookmark_action`, and the card knows nothing but that word: a beneficiary posts to `update_saved_event`, which swaps the button with the partial of the same name; an anonymous visitor opens `create_saved_event_modal`, inviting her to join the club; a signed-in pro gets no bookmark at all. Paging is the shared `<c-components.pagination>` component, fed by the `elided_pages` filter (`templatetags/pagination.py`) because the eliding arguments cannot be passed from a template.

**School autocomplete:** one endpoint, `search_schools`, parameterised by a `scope` query param. `views/search_views.py` holds the `SCOPES` registry, where each scope decides four things: which subset of `School` it searches, whether a numeric token matches the postal code, the ordering, and the template rendering one row of the dropdown. Adding a périmètre means adding an entry, not a view. The single cotton component is `ui/templates/cotton/components/form_fields/school_search.html`; the selected school's UUID lands in the hidden id field, and its `prefill` var says whether the search starts with the field's value — `structure_name.html` empties the search of a type other than the one the name was saved with.

**Formation autocomplete:** `search_formations`, scoped the same way through its own `FORMATION_SCOPES` registry (`secondary`/`higher_ed`, matching `Formation.secondary`/`higher_ed`), further narrowed to a selected school's catalogue via `FormationQuerySet.taught_at`. The cotton component is `formation_search.html`; every template pairs it with a `school_search` block, passing it the same `scope` literal so a level that only offers secondary schools only ever offers secondary formations. `TrainingExperienceFormMixin.resolve_formation` (`forms/mixins/training_experience_form_mixin.py`) enforces the same scoping server-side, including the établissement-not-found fallback. Where the level picks the scope, each block passes the searches `prefill` only when the record fits it (`form.school_scopes` / `form.formation_scopes`): switching to a level the school or formation is not taught at empties them, switching back restores them.

**Object storage:** any S3-compatible provider (currently OVHcloud) through `django-storages[s3]`; buckets, provider setup and review apps are in `infra/object_storage/README.md`. In the code:

- `STORAGES` has a private `default` (its `url()` is presigned for 5 minutes) and a `public` one (unsigned, cacheable URLs). A model field targets the public bucket with `storage=` a callable returning `storages["public"]`.
- Files never go through the app: `CreatePresignedUpload` (`services/storage/`) signs a PUT the browser sends straight to the bucket, whose signed headers (exact `Content-Length`, checked against a maximum before signing, `Content-Type`, ACL, `Cache-Control`) the bucket enforces. The key is a UUID under a prefix, never the client's filename.
- Without `S3_PRIVATE_BUCKET` (local dev, tests) both storages fall back to the disk, and the same PUT is signed by Django (`utils/local_upload.py`) and received by `create_local_upload`, which enforces the same policy.
- A private file is never linked by its presigned URL — it expires — but by an app route that checks permissions and redirects to a freshly signed one.
- PDFs offered for download are not in the repo: they are dropped by hand under `downloads/` in both public buckets, and templates link them with `{% download_url '<key>' %}` (`templatetags/links.py`), prefixed by `DOWNLOADS_URL` — staging's bucket everywhere but production. Procedure in `infra/object_storage/README.md`.
- An upload no record ends up holding is deleted nightly by `purge_orphan_images` (`cron.json`), which reads each prefix against its model through `IMAGE_HOLDERS` (`services/storage/purge_orphan_images.py`): a new upload prefix goes there.
- Tests use the `s3_storages` fixture (moto), which does **not** enforce signed headers: assert on the signed URL (`X-Amz-SignedHeaders`) instead.

**Audit trail:** `django-simple-history` middleware is active — models that need history tracking use `HistoricalRecords`.

### Frontend

**Stack:** Tailwind CSS via `django-tailwind-cli` + DaisyUI. Pre-commit rebuilds Tailwind on HTML/CSS changes with the official Tailwind CLI, daisyUI loaded as a plugin (`TAILWIND_CLI_DAISY_UI_SOURCE = "plugin"`) from the bundles django-tailwind-cli downloads into `.django_tailwind_cli/`, then deletes the older binaries left there. Both versions are pinned in settings (`TAILWIND_CLI_VERSION`, `TAILWIND_CLI_DAISY_UI_VERSION`): bumping one changes the stylesheet, so check the pages it styles. Alpine.js + HTMX for interactivity.

**Component system:** `django-cotton` components live in `ui/templates/cotton/`: layout components (base, email, partials) in `layout/`, UI primitives (button, card, badge, icon…) in `components/`, larger compositional patterns in `patterns/`. A file `foo_bar.html` is used as `<c-components.foo-bar>` or `<c-components.foo_bar>`.

**When to make a component:** a page template holds the page's layout and wording, not a widget's internals. A piece of UI becomes a cotton component — even while a single page uses it — as soon as it stands on its own: it carries its own behaviour (Alpine state, focus handling, ARIA), or its markup would otherwise be repeated. Such a component is not the "abstraction for single-use code" the simplicity rule warns against. When it shows a model, hand it the instance and let it read what it needs — `job_posting_domains` takes the job posting, not its `domain_labels`, like `job_posting_card` and `job_posting_logo` — and name it after that model; plain values are for the primitives no model feeds (button, badge, icon). Before writing markup, look in `ui/templates/cotton/` for a component that already does it, and extend that one with a var rather than writing a near-copy.

**SVG icons:** source SVGs go in `ui/svg_source/`. `build_svg_sprite` (`make icons`) compiles them into `ui/static/svg/sprite.svg`, and `<c-components.icon name="…">` points a `<use>` at that sprite **as an external file**; `variant="image"` shows `static/images/<name>.webp` instead. The script redraws the icons as plain centred strokes at half the width so none depends on a clip-path (the Penport exports create bold-rendering bugs on Firefox). The `codex-*` letters keep a `clipPath`, but it only repeats a crop their `viewBox` already applies.

## Code conventions

- Ruff with line length 99, Django rules (DJ), PEP8 (E/W), logic (F), and import sorting (I). Double quotes.
- Human-readable code: the top-level function reads like prose, the mechanics pushed into well-named private helpers (see `_on_user_saved` and its `_schedule_contact_upsert` / `_contact_was_previously_synced` helpers in `signals.py`).
- Mixins, custom Managers / QuerySets and utility modules isolate behaviour (Basecamp-style concerns); service objects hold procedural logic with success/failure states. Keep models and views lean.
- Avoid unnecessary guard clauses and intermediate variables. Prefer native framework solutions over custom ones.
- Comments are the exception, in templates and tests too: clear code explains itself. Before writing one, rename or refactor until it is no longer needed; keep it only for what the code cannot say (the reason behind a surprising choice, a workaround, a contract with another file), in one line when possible.
- Docstrings and comments are in English. Only what the user sees is in French: CLI output, validation messages, `verbose_name`, templates and emails.
- User-facing French is written in the feminine (the site explains why on `pourquoi_nous_ecrivons_au_feminin`): « inscrite », « une mentore », « ta date de naissance ». Pros are addressed with « vous », beneficiaries with « tu ». In templates, French typography puts `&nbsp;` before `: ; ! ?`.
- Do not reference AI tools (Claude, Cursor, etc.) in code, comments, or commits.

## Testing

- `pytest` with `@pytest.mark.django_db` for any test touching the database; Django's `client` fixture and `reverse()` for view tests.
- No factory_boy — plain model instantiation or pytest fixtures.
- Imports go at the top of the test module, not inside the test, unless the test needs the patched object an import inside a `with patch(…)` returns.
- Mails land in `django.core.mail.outbox` without any setting: pytest-django already switches to the locmem backend.
- Name a view's tests after the view: `test_update_user_valid_saves_and_returns_info_card`, not `test_account_edit_...`.
- A data migration is tested in `tests/migrations/test_<migration>.py` until it has run in production; the test is then deleted, since a migration that has run guards nothing. When its function only needs today's models, import it with `importlib` and call it with `django.apps.apps`; when it reads a column the migration then removes, migrate with `MigrationExecutor` to the state before it.

### Test layout

`techpourtoutes/tests/` mirrors the app package, one directory per source directory.

**One source file, one test file, matching name.** `services/brevo_api/upsert_contact.py` is tested by `tests/services/brevo_api/test_upsert_contact.py` — never a grab-bag `test_services.py`. `ui/tests/` mirrors the `ui` app the same way. Both apps are listed in `testpaths`.

A few tests have no single source file and stay at the root of `tests/`: `test_seo.py` (meta/og tags in the base template), `test_urls.py` (route conventions, legacy redirects), `test_error_pages.py` (403/404 handlers), `test_collectstatic.py` (the production static storage), `test_url_fields.py` (every `URLField` holds as many characters as `URLValidator` accepts). Shared helpers sit there too: `birth_dates.py` (`birth_date_for_age`), `sitemap_exclusions.py`.

### Fixtures

- `techpourtoutes/tests/conftest.py` — available everywhere: `pro`, `beneficiary`, `school`, `higher_ed_school`, `formation`, `higher_ed_formation`, `experience`, `beneficiary_experience`, `event`, `job_posting`, `moderator_pro` / `event_moderator_group`, `inactive_user`, `valid_pro_model_data`, `s3_storages`, `mock_geocoding`, plus `school_record` / `formation_record` / `formation_action_record` / `carif_oref_record`, builders returning one source row with its real keys.
- Directory-level `conftest.py` for fixtures shared within one directory only (`tests/admin/conftest.py`, `tests/services/brevo_api/conftest.py`). Don't promote a fixture to the root `conftest.py` until a second directory needs it.
- The root `conftest.py` (project root, not `tests/`) holds autouse fixtures for the whole suite: in-memory cache, simple static storage (no manifest), eager Celery, mocked Brevo SDK. It also sorts the transactional tests — e2e included — last again, after pytest's regrouping by browser.

### End-to-end tests

`tests/e2e/` drives a real browser via `pytest-playwright` against `live_server`, with shared steps in `tests/e2e/helpers.py`. Browsers are not installed by `make install` — run `uv run playwright install chromium` once, otherwise those tests error out on a missing binary. `make test-fast` leaves them out.
