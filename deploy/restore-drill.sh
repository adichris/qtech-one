#!/usr/bin/env bash
set -euo pipefail
umask 077
export PGPASSWORD="${POSTGRES_PASSWORD:?POSTGRES_PASSWORD is required}"
backup_id="${BACKUP_ID:?Set BACKUP_ID to an existing timestamp directory}"
restore_database="${RESTORE_DATABASE:?Choose a fresh dqtech_restore_* database}"
[[ "${backup_id}" =~ ^[0-9]{8}T[0-9]{6}Z$ ]] || { echo 'Invalid backup id'; exit 1; }
[[ "${restore_database}" =~ ^dqtech_restore_[a-z0-9_]+$ ]] || { echo 'Restore drills require a fresh dqtech_restore_* database'; exit 1; }
cd "/backups/${backup_id}"
sha256sum -c SHA256SUMS
# createdb fails if this database exists. Never drop or overwrite a live database.
createdb -h db -U dqtech "${restore_database}"
pg_restore -h db -U dqtech --no-owner --no-privileges --exit-on-error -d "${restore_database}" database.dump
psql -h db -U dqtech -d "${restore_database}" -v ON_ERROR_STOP=1 -c 'SELECT count(*) AS organisations FROM workspace_organisation;'
mkdir -p /restore-check
tar -xzf private-media.tar.gz -C /restore-check
printf 'Restore drill completed in %s. Verify business records and private files before recovery use.\n' "${restore_database}"
