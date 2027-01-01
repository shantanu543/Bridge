# Implementation plan and SDLC gates

**Status:** On 2026-12-27, added recipient referral preferences, monthly limits, duplicate prevention, recipient responses, asynchronous profile exports, and email-confirmed account access revocation. See the account controls notes below. Foundation, Phase 1, and Phase 2 were approved. On 2026-11-06 the product owner directed completion of the remaining local application feature areas and requested that sign-in changes be deferred. This authorizes local feature development through Phases 3–7; it does not authorize a production release or Git commit. Phase 8 and production operations remain separately gated.

## Foundation stage — requirements Phase 0 (approved)

- Inspect repository and references; preserve existing work.
- Add the native Android and FastAPI skeletons, modular boundaries, design-system/navigation shell, local PostgreSQL setup, environment templates, CI scaffold, and required engineering documentation.
- Keep cloud accounts, provider approvals, actual credentials, deployments, and production data outside this phase.
- Exit review: source tree is coherent; configuration and ownership boundaries are documented; dependency/runtime limitations are reported. No Git commit is implied.

## Phase 1 — Authentication and onboarding (approved)

Google Credential Manager, email/password with verification/reset, Bridge sessions and account linking, consent, approved GitHub/LinkedIn integrations and fallbacks, resume upload/parsing, profile review/edit/preview, and import provenance. Implemented in the working tree: native Google sign-in exchange, Bridge-managed email/password registration/verification/reset, opaque access and rotating refresh sessions, Android encrypted session storage, Terms/Privacy acceptance UI driven by configured policy URLs, private manual profile editing/confirmation, a local profile preview, privacy audience preference, and field provenance. The Android source-selection screen explains that imports are unavailable until configured.

Still needed to complete all Phase 1 requirements: product-approved Terms/Privacy/import-consent text and versions; Google OAuth client IDs and verified email delivery; approved GitHub OAuth application; LinkedIn API approval and credentials; private S3 upload configuration, malware scanning/parser worker, and retention policy; import review UI and end-to-end provider/import verification. No credentials or production secrets are included in the repository.

The local environment now has Java 17, Android SDK, Python virtual environment, and Docker. The Android dev-debug build and local database migration have been run for the current working tree. Phase 1 provider/legal/storage dependencies remain open as described above.

## Phase 2 — Bridge Score and Passport (approved; partial implementation)

Implemented: private server-side evidence-completeness scoring, versioned score snapshots/history, not-ready states until a confirmed profile has sufficient evidence, member-safe improvement suggestions, a separate verification state, owner-only Passport API, and Android score ring/Passport view. The internal rubric is persisted separately and omitted from member responses. No provider source contributions, public percentile, public link, or member-visible sharing have been implemented.

Implemented: owner-controlled field visibility for member profile views and Discover. Remaining: an authorized reviewer role and audited verification decisions; score visibility controls; explicit share/revoke/expiry flows and share-sheet integration; and member-requested score review. These require product privacy/reviewer policy before they can be safely exposed.

## Phase 3 — Intents, Discover, Connections, and safety foundation (in progress)

Implemented locally: seeded intent catalog, up to three member intents, discoverable confirmed-profile search with skill/name/headline filters at the API, request/accept/decline lifecycle, accepted-connection conversation creation, blocking and report submission APIs, and a native Discover/Connections UI. Implemented: skill/location filters, privacy-filtered member profiles, reversible dismissals, block confirmation and report reason/details UI. Search respects hidden fields. Broader authorization and accessibility review remains.

## Phase 4 — Chat and notifications (in progress)

Implemented locally: persistent direct messages, accepted-connection checks on read/send, in-app notification persistence for connection/message/referral/group activity, and a native conversation list/message composer/notification inbox. Implemented for direct chat: live invalidations/reconnect, read cursors and receipts, private bounded attachments and send/upload limits. FCM delivery and notification preferences/quiet hours have been verified locally. Production file scanning, object storage, retention and broader device/network testing remain.

## Phase 5 — Cohorts (in progress)

Implemented locally: public directory, create/join, persistent member posts, and membership checks for discussions. Implemented: member-only comments and reactions. Implemented: member directory, public open/approval/invitation policies, private invitation-only Cohorts, join request review, member removal, moderator management, ownership transfer, leave, and audited post hide/restore. Implemented: individual comment hide/restore and Cohort content reports with reviewer-only evidence. Broader scoped moderation review remains.

## Phase 6 — Pods (in progress)

Implemented locally: private-by-default creation, optional discoverable join, transactional 10-member join cap, expiry, read-only behavior after expiry, member-only persistent chat, and native create/list/chat screens. Implemented: admin invitations to accepted connections, recipient acceptance/decline, and capacity checks on acceptance. Implemented: member management/admin transfer, resources and archive controls. Implemented: two-way block filtering for Pod messages/resources and suppression of new notifications between blocked members. Implemented: Pod message/resource reporting controls. Remaining: roster treatment and broader lifecycle verification.

## Phase 7 — Ask for Referral (in progress)

Implemented locally: accepted-connection eligibility, request state/history and recipient response, account-lifetime quota of 10 serialized by a per-account database lock, and native request/history UI. Implemented: recipient opt out and monthly caps, duplicate pending request prevention, and recipient response controls. Implemented: sender-only withdrawal of pending requests with a confirmation dialog and unchanged lifetime quota. Remaining: idempotency/rate limits and additional anti-abuse review.

## Account controls

Profile exports are generated by a separate database backed worker. Downloads require the owner session and a short lived single use token. Exports include account email, profile fields and provenance. Credentials, private messages and raw provider data are excluded.

Account deletion requires a code sent to the verified email. Confirmation revokes sessions, removes login identities and credentials, clears profile fields and records the request. Shared content remains linked to the inactive account. Retention policy, removal of stored files and backup handling still need production review.

## Phase 8 — Production hardening and release (separate approval required)

Security/privacy/accessibility/performance reviews, backups/restore, monitoring, store preparation, operational runbooks, and staged production release. Production deployment always requires explicit authorized approval.

## Company SDLC

### Branch and review flow

- `feature/*`, `bugfix/*`, `hotfix/*` short-lived branches; pull request and passing gates required.
- `develop` integrates changes and promotes to `dev`.
- `release/*` or a versioned release candidate promotes to `stag`.
- Protected `main` accepts reviewed, CI-passing changes; production only from an approved version tag/commit.
- Do not commit directly to `main`. Remote branch protections and reviewer settings require repository-owner access; they have not been configured here.

### Environments and promotion

Persistent environments are only `dev`, `stag`, and `prod`, isolated across database, identity, storage, queues, credentials, logs, and deployment roles. CI may create ephemeral test resources but not a fourth persistent application environment. Use synthetic/seed data in non-production; never copy production personal data.

Build once, deploy to `dev`, promote the same immutable image/artifact to `stag`, complete regression/product acceptance, then promote that same digest to `prod` after explicit approval. No hosted environment has been provisioned by this foundation.

### CI gates

Pull requests should run Android formatting/lint/unit tests/build; backend format/lint/type checks/tests/API contract checks; isolated PostgreSQL integration checks; dependency/container/secret/IaC scans; Terraform validation/plan review; and migration compatibility checks as those pieces are introduced. CI should publish artifact identity/SBOM where supported. The initial workflow is a scaffold; validate and harden it after the required toolchain and repository settings are available.

### Infrastructure and operations

Terraform modules and environment-specific configuration go through reviewed pull requests. Store state remotely, encrypted, versioned, and locked; restrict state access. Production applies need approval. Add per-environment budgets, cost alerts, backups/restore drills, dashboards, alarms, health checks, release records, and forward-fix/rollback runbooks before release.

## Per-phase exit checklist

For each phase, review scope and open dependencies; implement; run relevant build, lint, unit, integration, UI, security, migration, and accessibility checks; record pass/fail and limitations; update API/DB/docs. Production promotion and external provider use still require their own approvals. Never mark provider-dependent functionality complete without real approved credentials and a successful integration path.

### Community administration and moderation

Pod admins can manage membership, transfer admin access and archive Pods. Members can
share HTTPS resources. The restricted moderation API provides a report queue and
records reviewer decisions. An authorized database operator can grant or revoke
reviewer access using `PYTHONPATH=backend python -m app.services.grant_reviewer USER_UUID`
with the optional `--revoke` flag. Reviewer UI, escalation handling and moderation
policy remain open.

## Integration verification on 2026-12-31

Google sign-in was verified on the emulator with a live Bridge session. PostgreSQL
integration tests now cover private Pod access, invitations, resources, archiving,
connections-only discovery, referral opt-out, duplicate prevention, quota retention
after decline, and owner-only single-use profile exports. Discover now enforces
connections-only visibility. Referral decisions lock their row to serialize responses.
Tests run on a separate disposable database and leave development accounts unchanged.

## Direct chat iteration on 2026-12-31

Added authenticated live invalidations, Android reconnect with durable REST resync,
monotonic read cursors, unread counts, read receipts, earlier history loading, bounded
private attachment upload/download and per-member send/upload limits. Attachment
support covers PNG, JPEG and PDF up to 2 MiB. PostgreSQL tests exercise live updates,
reconnect snapshots, read state, file access and send throttling. Production file
scanning, object storage and retention remain open. Live changes are detected by a
one-second database check and currently apply to direct conversations.

## Notification controls and FCM foundation

Implemented category preferences, timezone-aware quiet hours, session-bound device
registration and durable per-device delivery records with retry and invalid-token handling.
Android includes permission UI, WorkManager processing, generic lock-screen text and
notification-inbox navigation. PostgreSQL tests use a fake FCM transport. Real FCM delivery
remains unverified until local Google authorization and a device registration succeed.
Terms/Privacy documents and GitHub OAuth application are not yet supplied.

Live FCM delivery was verified on the Android emulator with a synthetic demo event.
The device registered successfully, the outbox recorded SENT and Android displayed
an alert with generic text. Local ADC is configured. Fourteen backend tests and
Android build/lint checks pass for this iteration.

## Xpo Labs policy drafts and GitHub sign-in

Recorded Xpo Labs, joinabridge@gmail.com, joinabridge.com and the GitHub owner
shantanu543. Draft Terms and Privacy documents are under docs/legal. They have no
effective date and have not been activated as onboarding policies. Jurisdiction,
registered address, launch markets, member age and retention decisions remain open.

GitHub authorization-code sign-in is implemented with state, PKCE, a separate Android
completion secret, one-use callback/completion and callback-log redaction. Provider
tokens stay on the server during exchange and are not persisted. No email-based
account merging or professional-field import is performed. PostgreSQL tests mock the
GitHub exchange. Live verification awaits OAuth application registration and credentials.

## Member profiles and safety iteration

Added owner field audiences (private, connections, members), member-safe profile details,
skill/location search, persisted not-interested dismissals with undo, report reasons and
block confirmation. Overall profile visibility, confirmation, account status and blocking
still gate access. Hidden fields are excluded from search predicates and responses.
Private names are masked in connection/chat lists and Pod member directories. Default
card fields retain their existing member audience, while expanded professional fields
are private until the owner shares them. No resumes, email, source records or score
internals are included in member profile responses.

## Cohort controls verified on 2027-01-02

Private Cohorts require invitations. Public Cohorts can be open, approval-required
or invitation-only. Invitations do not grant discussion access until accepted. Owners
must transfer ownership before leaving, and removed members cannot rejoin themselves.
Moderators can hide/restore posts with recorded reasons. Hidden posts cannot be read,
commented on or reacted to through the discussion endpoints. Concurrent joins serialize
on the Cohort row and preserve a single membership.

Android includes policy selection, My Cohorts filtering, member lists, join request
review, invitations to connections, member/moderator controls, ownership transfer and
post moderation history. Creation/post drafts remain available after failed requests.
Individual comment moderation, Cohort reports and shared-content block filtering were added in the content safety iteration below. Existing private/public profile field rules apply to member names.


## Content safety verified on 2027-01-02

Android Cohort discussions offer report actions for other members' posts/comments,
moderator comment hide controls and comment restoration from the audit history.
Reports resolve the author server-side and preserve a bounded evidence snapshot for
explicitly authorized reviewers. Membership, parent-post visibility, self-report and
two-way block checks apply. Group content reports are limited to five per minute.

Cohort posts/comments/reaction totals and Pod messages/resources exclude blocked
members in both directions. Direct discussion IDs cannot bypass the block. New
Cohort/Pod notifications are suppressed between blocked members; existing notifications
are not deleted. Group membership and administrative member rosters are retained.

The next reporting iteration adds Android Pod controls, direct-message/referral reports
and the restricted native reviewer console (documented below). Report deduplication is covered below. Roster UX for blocked members remains separate. Existing member/profile reports remain
available. Production/legal/provider dependencies remain as documented earlier.
See content-safety-test-results.md for verification details.


## Reporting workflows verified on 2027-01-02

Android now has one report dialog for Cohort posts/comments, Pod messages/resources,
incoming direct messages and incoming referral requests. Own-content controls are
omitted; server authorization remains authoritative. The dialog stays open with its
draft and error when submission fails, and closes on success. Corrected the report
and comment-moderation Retrofit paths to include api/v1.

Direct-message reports require conversation participation; referral reports require
request participation. Authors and text evidence come from server records. Attachment
reports retain an attachment ID, never a binary payload. Existing two-way block and
self-report checks and the shared report rate limit apply.

Explicitly granted reviewers have a Review entry with text evidence and a decision
confirmation. Dismiss, escalate and suspend decisions require a note and are audited.
Own/reported-member conflicts are disabled in the UI and rejected by the API.
No production reviewer accounts were provisioned. A temporary grant to the synthetic
local demo account was removed after the emulator smoke test.

Local demo session refresh now preserves onboarding/demo flags only while the local
dev bypass is enabled. Normal users continue through normal consent/profile checks.
See reporting-workflows-test-results.md. The deduplication, paginated/history/escalation queues and attachment evidence review
iteration is documented below.


## Moderation evidence and history — 2027-01-02

Active OPEN/ESCALATED reports are deduplicated by reporter, source type and source ID,
including legacy profile reports. Database uniqueness handles concurrent retries.
Duplicates return the original ID with HTTP 200 and preserve the original details;
new reports return 201. Resolved reports remain history and allow a later new report.
All valid submission attempts still consume the shared rate limit.

The native reviewer queue supports Open, Escalated and History filters, stable cursor
pagination, load-more and decision notes/timestamps. Escalated reports can be resolved
with a dismissal/suspension; repeated escalation is rejected. Legacy OPEN queue API
remains compatible. Reviewer queue responses use Cache-Control: no-store.

Reports of attached direct messages save a private binary snapshot. Authorized,
non-conflicted reviewers can explicitly open it in-app, with PNG/JPEG image preview,
PDF page navigation, bounded rendering, pinch zoom and reset. Each successful binary
access is recorded. Reviewer revocation blocks subsequent requests. No external viewer
is launched. PDF preview temporary files are private to the app and removed after
rendering; preview bytes are cleared on close. Evidence follows its report's database
lifecycle, including existing account/report cascade deletion behavior.

Migration 20270102_0018 normalizes profile source IDs, preserves duplicate rows in
DUPLICATE history, prefers an existing escalation as the active report, and backfills
available authorized legacy direct-message attachments. Missing originals cannot be
reconstructed. See moderation-evidence-test-results.md for checks and emulator coverage.
