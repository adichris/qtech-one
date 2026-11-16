# DQTECH ONE implementation specification

## Product scope

The recovered requirements select Django 5.2 LTS, server-rendered templates, HTMX, Alpine, Tailwind 4, DaisyUI 5, and a shared database with organisation isolation. DQTECH services include drone surveying/training/servicing, Digital Skills and AI Academy, Telegenic Training, research support, institutional digital support, electronics price directory, Study Alliance, and Proxy Classroom at UENR Hall 2 with Digital Quotient WiFi. Shopping/Oscar and Legacy are separate platforms with link-out entry pages.

The earlier conversation's assistant specifications were unavailable as text. The implemented contracts below are explicit design choices, not a claim to reproduce missing documents. “Like Google” means a unified workspace, account, search, and app launcher; it does not imply Google product parity.

## Modules and data

This is a Django modular monolith with eleven installed business apps under `dqtech_apps`: organisations, accounts, services, academy, study, classrooms, directory, integrations, files, notifications and audit. Each owns its models, forms, views, URLs and admin registration as applicable. `core` supplies abstract tenant records and shared actions; `workspace` owns the dashboard/search and cross-module content orchestration, plus compatibility imports and historical migrations. `config` owns environment and root routing. Accounts owns MFA and authentication throttling; directory owns ingestion; integrations owns dashboard settings and SMTP routing.

New apps adopt the original `workspace_*` tables through state-only initial migrations; the workspace ownership migration removes only the old migration state. A reversible data migration retags content types while preserving their identities and permission grants. New workflow migrations add their fields/tables normally. URLs retain their existing names and paths. Both fresh installation and legacy ownership transfer are tested. At migration time, all original columns and rows across 27 tables matched the pre-upgrade backup.

| Boundary | Models | Principal routes |
|---|---|---|
| Identity | Django User, Organisation, Membership, Invitation, LoginWindow; django-otp devices/tokens | `/accounts/…`, `/profile/`, `/team/`, `/join/<signed-token>/` |
| Services | ServiceRequest, RequestComment, Quote, Attachment | `/requests/`, assignment/comments/quotes, authorised file downloads, CSV export |
| Academy | Course, Enrollment, Lesson, LessonCompletion, Question, QuizAttempt, Certificate | `/academy/`, `/lessons/`, `/certificates/` |
| Study | StudyGroup, members M2M, DiscussionPost, Attachment | `/study/`, member discussion, moderation, private shared resources |
| Classroom | ClassroomSession, Booking | `/classroom/`, reservation/cancellation, attendance |
| Directory | PriceListing, PriceObservation, PriceSource | `/directory/`, source state, history; refresh/worker commands |
| Integration | ExternalPlatform | `/platforms/`, editable HTTPS links |
| Governance | Notification, AuditEvent | `/notifications/`, `/activity/` |

Tenant records have UUID primary keys, organisation ownership and timestamps. Membership is unique by organisation/user; enrolment, lesson completion, booking, and certificate are unique by their parent/user. Sessions have a positive-duration constraint. An attachment must have exactly one parent: request, study group or course. Source URLs are unique per organisation. Certificates snapshot recipient/course names and support revocation. Academy adds a scoped lead instructor and resource links. Services adds a one-to-one service brief, assigned/due milestones, version-linked quotations and private-file deliverables with versioned approval.

Tenant model saves validate that related tenant records have matching organisation ownership. Browser views fetch parents through organisation-scoped querysets and assign organisation/user fields server-side. Bulk SQL/update/bulk_create and direct database access bypass model validation; future import code must preserve tenant invariants. No PostgreSQL RLS or composite cross-table ownership constraint is claimed.

## Permissions

| Capability | Member | Staff | Manager | Owner |
|---|---|---|---|---|
| Own requests, comments, files, quotation decisions | Yes | Yes | Yes | Yes |
| Organisation request queue, status, quotations, CSV export | No | Yes | Yes | Yes |
| Operator assignment | No | No | Yes | Yes |
| Browse/enrol/learn/assess/book/join | Yes | Yes | Yes | Yes |
| Group discussion/files | Joined groups | Joined groups | All active groups | All active groups |
| Create/edit/archive learning/group/session/listing content | No | No | Yes | Yes |
| Moderate posts, manage price sources/platform links | No | No | Yes | Yes |
| Attendance register | No | Yes | Yes | Yes |
| View team/audit log, invite members or staff | No | No | Yes | Yes |
| Invite managers, change roles, suspend/restore membership | No | No | No | Yes |

Django platform administration is separate and reserved to superusers for workspace models. Organisation staff are not automatically Django `is_staff`. The platform superuser must still have organisation membership to use a workspace. An active selected membership is rechecked for every workspace request. Revoking selected membership denies access instead of silently switching organisations.

## Workflow rules

- Assigned staff instructors can manage materials, lessons and questions for their own courses and view learner reports; this does not grant team/organisation settings access. Managers assign instructors from active organisation operators. Course files require enrolment or teaching authority.
- Service briefs constrain work type to the request's service. Milestones have assigned operators and planned → active → done transitions. Request completion is blocked until milestones finish and current deliverables are accepted. Only request authors review deliverables; requested changes are resolved through replacement files/versions, preserving history.
- Operators can revise unaccepted quotations. Superseded quotations cannot be accepted, and accepted quotations cannot be silently changed. Shopping links can append an explicitly configured referral parameter/code; no commission or identity-sync behavior is assumed.
- Certificate holders can share signed verification links. Public verification shows the certificate status and snapshot identity only with a valid signed link; revocation takes effect on that link. Managers can revoke certificates.

- Requests move submitted → review → active → done; cancellation is allowed before completion. Assigned operators are preserved when another operator advances status. Authors and operators can communicate; unrelated members cannot read requests or their files.
- Quotations are issued by operators. Only the request author decides; decisions are terminal and invalid after expiry/closed requests. A request can have only one accepted quote through the application workflow, serialized on the request row. This is commercial approval, not payment processing.
- Published, unarchived courses are visible to learners. Enrolment is capacity-controlled. Only enrolled learners record completion or take assessments. All published lessons plus a server-graded assessment result of at least 70% issue one certificate. Clients cannot submit their own score or progress. Certificates are private to the recipient and organisation managers; they are printable and can be saved as PDF by the browser.
- Groups require membership to read/post/download; managers can moderate. Text is escaped, not treated as HTML. Posts paginate.
- Reservations lock the user's membership and session rows on PostgreSQL to prevent concurrent overlap and over-capacity. Times cannot be moved after reservations; managers cancel and create a replacement session. Cancelled sessions cannot accept bookings; affected users receive in-app notifications. Attendance is recorded per reservation.
- Content is archived/cancelled instead of destructively deleted through workspace controls. Global platform administration remains privileged.
- Uploaded files are limited to 10 MB and allowlisted extensions. All downloads use authorisation, attachment disposition, octet-stream content type, no-store and nosniff. No public media path is configured. Extension checks are not malware scanning; add a scanning/quarantine service before accepting untrusted public uploads.
- Invitations expire after seven days, are single-use and revocable, and never reactivate suspended memberships or change existing roles. Existing accounts must sign in with the addressed email. Invitations are shared manually; automatic email dispatch is not implemented.
- MFA uses django-otp TOTP replay prevention/throttling and single-use static recovery codes. Setup rechecks password, protects the seed from caching, and displays recovery codes once. Confirmed MFA applies to both workspace and admin sessions. MFA is opt-in, not an enforced organisation policy.
- Password reset uses Django tokens with a one-hour expiry and non-enumerating responses. Production SMTP must be configured; no live delivery has been claimed.
- A database-backed authentication throttle covers account forms, invitation acceptance and admin sign-in, alongside django-otp verification throttling. Reverse-proxy client-IP rate limiting is also required for production traffic.

## Price ingestion and infrastructure

Organisation owners manage IntegrationSettings in `/settings/connections/`: platform URLs, SMTP, per-organisation source approvals, WiFi details and hosting notes. A separate deployment key encrypts SMTP passwords/WiFi API keys; these values are not returned to browsers or audit logs. Saves require owner access and password confirmation. Dashboard host approval is scoped to its organisation and is combined with optional server-global source approvals. Enabled SMTP serves password recovery through the user's first active membership; fallback is the server email backend. WiFi and hosting values are setup details, not automatic provisioning or deployment.

Approved source hostnames are controlled by organisation owners in dashboard settings, with optional server-wide approvals. A worker reads enabled source records, checks robots policy, resolves and rejects non-public addresses, pins TLS connections to a resolved public IP with hostname certificate verification, rejects redirects, and caps body size. Supported JSON-LD Product offers produce organisation-scoped listing updates and immutable observation rows through the application. Failures update source status and preserve prior listings. This adapter does not render JavaScript, bypass login, or implement site-specific scraping.

Docker includes Node frontend compilation, Python/Gunicorn, PostgreSQL, persistent private media and database volumes, an hourly price worker and optional Caddy HTTPS proxy. Environment variables configure secrets, SMTP, hosts, proxy trust and source allowlist. CI includes a PostgreSQL-backed test job. Liveness and readiness are separate endpoints; console logging is supplied. Expired authentication windows/sessions have a cleanup command.

## Deployment acceptance and external boundaries

The local application and test evidence are supplied in `VERIFICATION.md`. PostgreSQL 16.4 migrations, the complete suite, concurrent seat/course capacity, overlapping-booking prevention, ownership/permission migration and an isolated logical snapshot restore have been exercised. Native PostgreSQL dump/media backup and restore container services plus a guarded logical-snapshot command are supplied. The chosen production environment still needs Docker/CI execution, HTTPS/domain setup, live SMTP/source verification, off-host backup policy and native restore rehearsal, monitoring, security review and business-user acceptance. Audit records are read-only in the admin UI, not externally immutable storage.

WiFi control requires the actual controller/RADIUS API, service credentials and provisioning contract. Shopping cards support configured referral query parameters; signed token exchange, commission handling and shared identity still require the separate platform contracts. SSO needs the chosen identity provider and membership-mapping policy. Payments need a selected gateway and accounting rules. Drone/GIS flight processing, physical servicing operations, live video hosting, a collaborative office suite, realtime chat and email hosting are not part of the delivered application workflows.
