# Deployment and recovery runbook

Use a supported Linux host with Docker Compose, DNS pointed at the host, TLS ports available, and protected secret storage. Review `.env.example` and replace every placeholder. `DJANGO_DEBUG=0` is required; set a unique Django secret, a separate integration encryption key, PostgreSQL password, domain allowlist and trusted CSRF origins. Set proxy trust only for the included controlled Caddy proxy. The application port binds to loopback.

## First deployment

```sh
docker compose build
docker compose up -d db
docker compose run --rm web python manage.py migrate --noinput
docker compose run --rm web python manage.py bootstrap --username owner --email owner@example.com
docker compose run --rm web python manage.py check --deploy
docker compose --profile production up -d web price_worker proxy
```

Open the domain, sign in, enable MFA, configure service details through Settings & connections, and follow the pilot acceptance checklist. `/health/` is liveness; `/ready/` queries PostgreSQL. Configure external monitoring and alerts for these endpoints, worker failures, disk capacity, database health and backup age. Review authentication rate limits with the real proxy/client-IP topology.

## Upgrade from the original workspace application

1. Put the deployment into a maintenance window and stop web/worker writes.
2. Take and verify a database/private-media backup. Keep the current application image and master encryption keys.
3. Deploy the new source/image and run `python manage.py migrate --plan`, then `migrate --noinput`.
4. The app ownership migrations are state-only: original `workspace_*` tables remain. Content types and permission grants move to their new app labels. New workflow migrations add tables/columns.
5. Run checks and pilot smoke tests, then resume web/worker services. Never fake ownership migrations or drop the original tables.

The local data-preservation check compares every original column/row across the original tables. Test a production backup in staging before applying the upgrade to real users. Application rollback after new workflow writes requires a planned database restore; changing source alone is not a safe schema rollback.

## Backups and restore drills

Run the backup service during a short write pause for a consistent database/files pair:

```sh
docker compose --profile tools run --rm backup
```

The output directory `runtime/backups/<UTC timestamp>/` contains a PostgreSQL custom-format dump, private media archive and checksums. Copy backups off-host into encrypted, access-controlled storage. Back up the deployment encryption keys separately. Define retention and recovery objectives with the business; schedule backups and alert on failures.

Test restoration into a fresh database, never into the live one:

```sh
BACKUP_ID=20261108T120000Z RESTORE_DATABASE=dqtech_restore_drill docker compose --profile tools run --rm restore_drill
```

The drill verifies checksums, creates a fresh `dqtech_restore_*` database, restores with failure-on-error, checks organisation records and extracts private media into the temporary container. It deliberately fails if the destination database exists. Perform application-level and file-download verification against the restored data before treating recovery as validated. These container scripts are supplied but Docker execution must be verified on the chosen host.

Run `python manage.py cleanup_runtime` daily. Test actual SMTP delivery and source refreshes after configuring real services; saving configuration is not proof of connectivity. Do not enable WiFi provisioning until the controller-specific adapter has been implemented and verified.
