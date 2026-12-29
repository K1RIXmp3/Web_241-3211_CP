#!/usr/bin/env bash
(
    set -euo pipefail
    psql --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" --set ON_ERROR_STOP=1 \
        --set app_password="$MRM_DB_PASSWORD" <<'SQL'
CREATE ROLE mrm_app LOGIN PASSWORD :'app_password';
ALTER DATABASE mrm OWNER TO mrm_app;
SQL
)
