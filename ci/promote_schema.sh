#!/usr/bin/env bash
set -euo pipefail

: "${MRM_MIGRATION_PYTHON:?Set the Python path for the migration environment}"
: "${MRM_UPSTREAM_SCHEMA:?Set the path to the verified upstream pg_dump}"
case "$1" in
    stage) backup=() ;;
    prod) backup=(--backup-dir "${MRM_DB_BACKUP_DIR:?Set the private PROD backup directory}") ;;
    *) echo 'Expected stage or prod' >&2; exit 2 ;;
esac

"$MRM_MIGRATION_PYTHON" ci/schema_digest.py db/schema.postgresql.sql "$MRM_UPSTREAM_SCHEMA"
exec "$MRM_MIGRATION_PYTHON" ci/migrate_checked.py \
    --before db/verified/0002.schema.postgresql.sql --after "$MRM_UPSTREAM_SCHEMA" \
    --from-revision 0002 --to-revision 0003 "${backup[@]}"
