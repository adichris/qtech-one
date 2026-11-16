# Modular release verification

Executed locally on 8 November 2026 with Python 3.12.14, Django 5.2.19, PostgreSQL 16.4, django-otp 1.7.5, cryptography 46.0.7, Node 24.20.0, Tailwind 4.3.5 and DaisyUI 5.7.50.

## Application and database checks

- PostgreSQL: **95 tests passed**, latest complete run 20.084 seconds. All three concurrent reservation/enrolment tests executed successfully.
- SQLite: **95 tests discovered**, 92 passed and the three PostgreSQL-only concurrency cases were explicitly skipped; run completed in 6.754 seconds.
- Both fresh migration installation and the state-only transfer from workspace to the dedicated apps were exercised.
- Migration test preserves an existing course, original content-type identity and a group permission grant across the app transfer.
- The upgrade comparison matched every original column and row across 27 existing workspace tables before browser-created pilot records were added. Original tables and M2M membership data remain in place.
- System check and production deployment configuration check pass without issues. The production check used an ephemeral verification secret and is not a deployment certification.
- Migration drift check: no changes detected. Python compilation succeeds; pip reports no broken requirements. Frontend build and static collection succeed.

The suite covers existing tenant, role, request, academy, community, classroom, identity/MFA and settings workflows, plus service-specific briefs, milestone scheduling/state transitions, closure gates, quotation revisions and old-version rejection, deliverable approval/change requests/replacement versions, assigned-instructor boundaries, private course materials, learner reports, signed certificate verification/revocation, referral redirects, snapshot checksums/private file inclusion and safe restore/overwrite guards.

## PostgreSQL concurrency

Independent connections submitted simultaneous requests for the last classroom seat: one reservation succeeded. One learner attempted overlapping sessions concurrently: only one booking persisted. Two learners competed for the last course place: only one enrolment persisted. These tests use PostgreSQL row locks, not SQLite concurrency assumptions.

PostgreSQL testing found and fixed recovery codes exceeding the OTP token column's 16-character limit; SQLite had accepted the longer values. The complete suite subsequently passed.

## Executed recovery drill

A portable logical snapshot of the local demo database and private attachments was restored into an isolated PostgreSQL database with a separate media directory. Counts matched across 35 model classes, private-file hashes matched, and the demo account's login password hash was preserved. The source application database was not overwritten. The archive itself stays in work/, outside the source deliverable; it contains sensitive data and is not distributed.

Native PostgreSQL/media backup and isolated restore container scripts are included, but Docker execution is still unverified. Logical snapshot verification is not a substitute for an off-host/native production recovery rehearsal.

## Browser workflows

Headless Chrome desktop at 1440×1080 and mobile at 390×844 verified the modular release:

1. Sign in and create a research service request; advance review/work status.
2. Issue a quote, revise it while preserving the original, and accept the current version.
3. Record a service brief; schedule, start and complete an assigned milestone.
4. Upload a private deliverable, submit it for approval, accept it, then complete the request.
5. Open the learner report, view an earned certificate and follow its signed public verification link.
6. Display the project/course pages on mobile without horizontal overflow.

No page errors or failing HTTP responses were observed in the successful release workflow run. Screenshots show the completed demo project and learner report. Browser testing also found and fixed native date/time edit fields rendering locale strings instead of ISO values; a quote revision render test protects that behavior.

Earlier retained checks also cover app launcher/HTMX filters, group discussion, learning-to-certificate issuance, owner-only settings, private downloads and mobile navigation. These are automated demo reviews, not business acceptance by actual users.

## Still requiring deployment/provider acceptance

Docker engine and CI execution, Linux runtime, Caddy/TLS/domain setup, native production backup restoration, real SMTP delivery, actual vendor source pages, selected WiFi controller adapter, signed external referral/commission contracts, malware scanning, monitoring, load/penetration testing and real business-user acceptance have not been executed. No external invitations, real price fetches, live email or WiFi provisioning were performed. Dashboard settings remain ready for the actual service details. See deploy/OPERATIONS.md, INTEGRATIONS.md and PILOT_CHECKLIST.md.
