#!/usr/bin/env bash
set -euo pipefail
umask 077
export PGPASSWORD="${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}"
backup_stamp="$(date -u +%Y%m%dT%H%M%SZ)"
backup_root="/backups/${backup_stamp}"
mkdir "${backup_root}"
pg_dump -h db -U dqtech --format=custom --file="${backup_root}/database.dump" dqtech
tar -C /private-media -czf "${backup_root}/private-media.tar.gz" .
cd "${backup_root}"
sha256sum database.dump private-media.tar.gz > SHA256SUMS
printf 'Backup created: %s\n' "${backup_stamp}"
