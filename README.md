# DQTECH ONE

Django 5.2 application for Digital Quotient Technologies Ltd. Uses Django templates, HTMX 2, Alpine.js 3, Tailwind CSS 4, and DaisyUI 5, with an organisation-scoped shared database.

The application is now separated into installed Django apps under `dqtech_apps/`: organisations, accounts, services, academy, study, classrooms, directory, integrations, files, notifications and audit. They share one authenticated workspace and database. Existing `workspace_*` tables, records, URLs and compatibility imports are preserved through explicit ownership migrations; content-type identities and permission grants are transferred.

## Delivered workflows

- Shared sign-in, organisation switching, app launcher, search, profile, password change/reset, authenticator MFA and single-use recovery codes.
- People and access: owner/manager/staff/member roles, signed seven-day invitations, membership suspension and restoration, last-owner protection.
- Service desk: drone, research, institutional support, and Telegenic intake; operator assignment; request state transitions; private conversation; quotations with author-only decisions and expiry checks; files/deliverables; CSV export.
- Academy: published/draft courses, lessons, HTTPS resource links, enrolment capacity, learner completion tracking, server-graded multiple-choice assessments, and printable course completion certificates.
- Study Alliance: group membership, member-only discussions and files, manager moderation.
- Proxy Classroom: session scheduling, seat capacity, overlapping-reservation protection, cancellations with notifications, attendance register.
- Electronics directory: manual entries, price history, approved JSON-LD source ingestion, robots checks, source status/failures, and an hourly worker.
- In-app notifications, searchable organisation audit log, content edit/archive controls, database readiness, production configuration, CI, and container definitions.

Service operations also include service-specific briefs, assigned/due milestones, quotation revisions with preserved history, and deliverable acceptance/change requests/replacement versions. Requests with outstanding milestones or current deliverables cannot close. Academy includes assigned staff instructors, private course files, editable resource links, learner reporting, and signed public certificate verification with revocation. Shopping supports optional dashboard-configured referral query parameters/codes; the separate platform must agree to consume them.

Shopping and Legacy stay separate. Their HTTPS destination URLs are configured under Connected platforms. No duplicate marketplace or Legacy implementation is included.

## Run locally

Requirements: Python 3.12+. Compiled CSS and browser scripts are included, so Node is only needed when editing the frontend.

```powershell
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements.txt
$env:DJANGO_DEBUG='1'
./.venv/Scripts/python.exe manage.py migrate
./.venv/Scripts/python.exe manage.py seed_demo
./.venv/Scripts/python.exe manage.py upgrade_demo
Get-Content runtime/demo-access.txt
./.venv/Scripts/python.exe manage.py runserver 127.0.0.1:8000 --noreload
```

Open http://127.0.0.1:8000. `start-demo.ps1` performs these steps on Windows with Python on PATH. Demo credentials are randomly generated and stored only in the ignored local runtime directory. Demo data includes sample prices, lessons, an assessment, quotation, and a conversation; it is not real business data.

For an empty real organisation, skip demo commands and use:

```text
python manage.py bootstrap --username owner --email owner@example.com
python manage.py createsuperuser
```

Bootstrap prompts for a password. The organisation owner can invite colleagues without platform admin access. Invitation links are displayed for private sharing; the app does not automatically email invitations. Password-reset email uses the configured email backend; local debug defaults to console output, production defaults to SMTP.

## Public website

`/` is the public DQTECH website for everyone, signed in or not; the workspace is at `/workspace/` (sign-in lands there). `/home/` redirects to `/`. Fonts are Inter and Montserrat (Google Fonts) and icons are Font Awesome 6 Free (cdnjs); programme icons are Font Awesome class names such as `fa-globe`. Pages: About, Programmes (`/programmes/`), staff profiles (`/people/`), Academy courses (`/courses/`), classroom sessions (`/events/`), Study Alliance (`/community/`), the price directory (`/prices/`) and a no-account **Request work** form (`/request-work/`).

- Programmes and staff profiles are managed in Django admin under **Public website**. Ten programmes and one staff profile are seeded by migration `website.0002`.
- Courses, sessions, study groups and price listings appear publicly only when their **Show on public website** box is ticked (off by default).
- **Request work** accepts any job or digital solution (software, IT and networking, WiFi, contract jobs, drones, research, training, or anything else), not only websites.
- **WiFi** (`/wifi/`) shows the Starlink-powered WiFi service: coverage area (`DQTECH_WIFI_COVERAGE`), data bundles and help-line contacts (both editable in Django admin, seeded from the flyer), the seven connection steps, the downloadable flyer, and a form to subscribe to a plan, request coverage or report a problem. A phone number is required there; email is optional. Bundles are still bought on the network with Mobile Money; the site takes no payments. Set `DQTECH_WIFI_WHATSAPP_URL` to show a WhatsApp group button.
- **My WiFi account** (`/wifi/account/`) lets WiFi customers see live data from Centipid Billing: plan, expiry, data used/left, online status, a 7-day usage chart, recent sessions, devices (MACs masked), payments with PDF receipts, a PDF statement, and loyalty points. Customers sign in with the WiFi (captive portal) username and password they already received by SMS — checked against Centipid, which must return the subscriber's password to the API key (`WIFI_PASSWORD_LOGIN=1`, 5 wrong tries per username per 15 minutes; passwords are stripped from every cached or displayed response) — or with a 6-digit code texted by Arkesel to the phone number on their Centipid account (10-minute expiry, 5 tries, 3 codes per number per 15 minutes, 30-minute session; unknown numbers get the same response). Set `CENTIPID_BASE_URL` (your workspace address), `CENTIPID_API_KEY` (a **view-only** key: Subscribers, Live sessions, Payments, Plans), `ARKESEL_API_KEY` and `ARKESEL_SENDER_ID`. Keys never leave the server. Centipid does not document response fields, so run `python manage.py centipid_probe 0241234567 [--sms]` with a real number to check which fields were found and to send a test SMS.
- Branding uses the dTech logo in `static/brand/` (web-sized copies of `static/DQ-TECH-transparent.png`) and the logo's blue, green, amber and crimson.
- Requests are stored against `DQTECH_SITE_ORGANISATION` (slug; defaults to the first organisation). Owners and managers review them under **Website enquiries** and can convert one into a service request in one click. The form has a honeypot, a consent checkbox and shares the authentication rate limit.

## Email alerts

Every in-app notification is also emailed to the recipient (if they have an email address), after the database transaction commits. People can switch this off on their Notifications page. Website enquiries send a confirmation with the reference to the requester. Delivery uses the organisation's enabled dashboard SMTP, otherwise the server email backend; failures are logged and never break the request. Set `DQTECH_SITE_URL` so links in emails are absolute, and `DQTECH_EMAIL_ALERTS=0` to disable all alert email.

## Dashboard connection settings

Organisation owners can open **Settings & connections** from the sidebar. It configures Shopping and Legacy URLs, SMTP email, approved price-source hostnames, WiFi provider/controller/site/API-key details, and intended hosting provider/public URL/notes. Saving requires the owner's password. Saving does not send a test email, contact a WiFi controller, change DNS, or deploy the application. The page labels WiFi/hosting as details awaiting setup.

Enabled dashboard SMTP is used by password recovery. An unauthenticated reset uses the account's first active membership's enabled SMTP settings; otherwise it falls back to server email configuration. Review this deterministic policy for accounts in multiple organisations. Dashboard SMTP supports public-address servers and TLS, not private-network mail servers.

SMTP passwords and WiFi keys are encrypted and never echoed to the browser. Blank fields preserve saved secrets; remove checkboxes delete them. Production needs a separate stable `DQTECH_INTEGRATION_ENCRYPTION_KEY`, set once in deployment secret storage. Generate a key with:

```text
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Back up that key separately from the database. Replacing it without migrating ciphertext makes stored secrets unreadable. Debug mode uses a development key derived from the Django secret. Platform/service details can then be managed in the dashboard without editing deployment variables. Infrastructure secrets, database connectivity, trusted hosts, DNS and TLS remain server responsibilities.

## Account protection

Open your avatar/profile and set up two-factor authentication. Confirm your password, add the manual setup key to an authenticator, enter its code, and save the eight recovery codes. Accounts with confirmed authenticators are challenged after sign-in, including for Django admin. Recovery codes are single-use. Disabling MFA requires a verified session and the password. Password reset does not disable MFA. Lost authenticator and recovery codes require a platform administrator to follow your identity verification policy.

## Build and verify

```text
npm ci
npm run build
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
python manage.py collectstatic --noinput
```

Use `DJANGO_DEBUG=1` locally. `VERIFICATION.md` records actual executed checks and their limits. Frontend libraries are served locally. Private files have no public media route and are returned only by authorised attachment download views.

## Production setup

Copy `.env.example` to `.env` and replace all placeholders. Configure PostgreSQL, a unique secret, domain/CSRF allowlists, SMTP, and a domain pointed at the deployment host. `settings.py` loads `.env` automatically for direct `manage.py` runs (real environment variables always take priority, blank values count as unset, and `DJANGO_SKIP_DOTENV=1` disables it); Compose passes it through `env_file`, and the Docker image excludes it. For local development a ready `.env` with `DJANGO_DEBUG=1`, SQLite and console email is enough.

```text
docker compose build
docker compose up -d db
docker compose run --rm web python manage.py migrate
docker compose run --rm web python manage.py bootstrap --username owner --email owner@example.com
docker compose run --rm web python manage.py check --deploy
docker compose --profile production up -d
```

### Seed production content

`seed_production` fills a real (non-demo) workspace with starter content: the organisation and its connected-platform entries, six Academy courses with lessons and quizzes (digital literacy, Python data analysis, AI productivity, drone operations, research methods, on-camera presenting), four Study Alliance groups, and the website programmes, staff profile and WiFi plans/contacts if they are missing. It is safe to re-run: it only creates what is missing and never edits, deletes or duplicates existing records. It never creates user accounts, passwords, bookings, prices or customer data, and it works with `DJANGO_DEBUG=0`.

```text
python manage.py seed_production --dry-run                          # preview, saves nothing
python manage.py seed_production --owner <superuser-username>       # create org + content, make that account owner
python manage.py seed_production --owner <username> --public --start-date 2027-01-11
docker compose run --rm web python manage.py seed_production --owner <username> --public
```

`--slug` picks the organisation (default `DQTECH_SITE_ORGANISATION`, else `dqtech`). `--public` lists new courses and groups on the website. Courses start a week apart from `--start-date` (default: a Monday about two weeks ahead), so check the dates before announcing them. `--skip-academy`, `--skip-community` and `--skip-website` limit what is seeded. Add classroom sessions and real vendor prices yourself.

Caddy supplies HTTPS and proxies to Gunicorn. Only set `DJANGO_TRUST_PROXY=1` when the proxy is controlled and sanitises forwarded headers; the included deployment keeps the direct web port on loopback. Private files and PostgreSQL use persistent volumes. Back up both, protect backups, and test restoration. The price worker should start after migrations, as in the sequence above. PostgreSQL 16.4 execution, concurrent reservations and a logical restore into PostgreSQL have been tested locally. Docker/Caddy execution and public deployment still require verification on the chosen host.

`/health/` is liveness; `/ready/` checks database connectivity. Run `python manage.py cleanup_runtime` daily to clear expired login-rate windows and sessions. Configure external error monitoring, infrastructure metrics, log retention, and an upstream login limit using the real client address. The app's shared database throttle uses the direct peer address and can group users behind a reverse proxy.

## Price ingestion

Organisation owners approve vendor hostnames under **Settings & connections → Price directory**. Managers can then add enabled HTTPS source pages under Price directory → Manage automatic price sources. The server-level `DQTECH_PRICE_SOURCE_HOSTS` remains an optional global fallback. Sources must publish JSON-LD Product/Offer records; arbitrary JavaScript sites require dedicated adapters. Review source permission/terms before enabling a site. The importer checks robots policy, rejects private-address DNS results, pins the connection to a public resolved address, rejects redirects, limits responses to 2 MB, and stores observation history.

```text
python manage.py refresh_prices
python manage.py refresh_prices --organisation 1
python manage.py run_price_worker
```

The worker refreshes hourly. Existing prices survive a failed refresh; the source page shows the last attempt and error. Current availability is not guaranteed by a recorded price. No real sources are preconfigured.

## Scope requiring external systems

See `deploy/OPERATIONS.md` for maintenance upgrades, native PostgreSQL/media backup services and isolated restore drills. `PILOT_CHECKLIST.md` supplies actual business-user acceptance journeys. Portable logical snapshots are also available:

```text
python manage.py snapshot_workspace --output /secure-backups/dqtech-snapshot.zip
```

Pause writes first. This sensitive archive includes account hashes, OTP secrets/recovery data, encrypted integration credentials, business data and private files. Protect it like the database; the deployment encryption key is not included. To rehearse recovery, configure `DQTECH_RESTORE_DATABASE_URL` to a different empty database, migrate it with `--database restore_check`, then use `restore_snapshot --input <archive> --media-root <separate-empty-directory> --confirm-empty`. The command refuses to restore into the live default database or live private-media directory. Logical restore verification was executed against an isolated PostgreSQL database, including private-file byte checks and preservation of the demo account's password hash. Native backup container scripts remain unexecuted until Docker is available.

This release implements the application workflows above. Live SMTP delivery, SSO/OIDC, payment processing, WiFi/RADIUS provisioning, signed Shopping referral/commission exchange, Legacy integration, storage malware scanning, deployment, production concurrency/load testing, and business-specific drone/GIS operations are not silently simulated. See `ARCHITECTURE.md` and `INTEGRATIONS.md` for exact boundaries and configuration inputs.
