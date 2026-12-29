#!/usr/bin/env bash
set -euo pipefail

role=$1
case "$role" in
    stage) bind=192.168.163.22; upstream=test; branch=dev; backup=() ;;
    prod) bind=192.168.163.23; upstream=stage; branch=prod ;;
    *) exit 2 ;;
esac
test "$(hostname -s)" = "mrm-$role"
test "$MRM_BRANCH" = "$branch"
target=$HOME/mrm-db-release
tools=$HOME/mrm-db-ci
release=$(tr -d '\r\n' < db/release-revision)
case "$release" in
    0002) previous=0001 ;;
    0003) previous=0002 ;;
    *) echo 'Unknown release revision' >&2; exit 2 ;;
esac
if [[ $role == prod ]]; then
    backup=(--backup-dir "$target/backups")
fi

export PGSERVICE="mrm-lab8-release-$role"
export PGSERVICEFILE="$target/pg_service.conf"
export PGPASSFILE="$target/pgpass"
export DATABASE_URL="postgresql://?service=$PGSERVICE"
export PATH="/usr/lib/postgresql/19/bin:$PATH"
export DOCKER_HOST="unix:///run/user/$(id -u)/docker.sock"
docker info --format '{{json .SecurityOptions}}' | grep -q '"name=rootless"'
name=mrm-lab8-release
port=8009
health="http://$bind:$port/healthz"
artifact=$PWD/mrm-release
image=$(cat "$artifact/image-id.txt")
[[ $image =~ ^sha256:[0-9a-f]{64}$ ]]
test "$(cat "$artifact/revision.txt")" = "$MRM_REVISION"
exec 9>"$target/release.lock"
flock -w 120 9

(cd "$artifact"; sha256sum --check image.tar.gz.sha256)
docker image load --input "$artifact/image.tar.gz"
test "$(docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$image")" = "$MRM_REVISION"

schema=$target/proof/$upstream-$release.sql
"$tools/venv/bin/python" ci/schema_digest.py db/schema.postgresql.sql "$schema"
"$tools/venv/bin/python" ci/migrate_checked.py \
    --before "db/verified/$previous.schema.postgresql.sql" --after "$schema" \
    --from-revision "$previous" --to-revision "$release" "${backup[@]}"

wait_ready() {
    local attempt
    for ((attempt = 0; attempt < 30; attempt++)); do
        if curl --fail --silent --max-time 3 --output /dev/null "$health"; then
            return 0
        fi
        sleep 2
    done
    return 1
}

old="$name-previous"
if docker container inspect "$old" >/dev/null 2>&1; then
    printf 'A previous deployment requires inspection at %s\n' "$old" >&2
    exit 1
fi
had_old=false
if docker container inspect "$name" >/dev/null 2>&1; then
    test "$(docker container inspect --format '{{index .Config.Labels "edu.mrm.lab"}}' "$name")" = 8
    if [[ $(docker container inspect --format '{{.Image}}' "$name") == "$image" ]] && wait_ready; then
        printf 'Application already serves %s at %s\n' "$MRM_REVISION" "$health"
    else
        docker stop "$name"
        docker rename "$name" "$old"
        had_old=true
    fi
fi
if ! docker container inspect "$name" >/dev/null 2>&1; then
    if ! docker run --detach --name "$name" --label edu.mrm.lab=8 \
        --network host --restart unless-stopped --no-healthcheck \
        --env-file "$target/app.env" --volume mrm-lab8-release-uploads:/app/static/uploads \
        "$image" gunicorn --preload --workers 2 --bind "$bind:$port" --access-logfile - app:app ||
        ! wait_ready; then
        docker logs --tail 25 "$name" >&2 || true
        if docker container inspect "$name" >/dev/null 2>&1; then
            docker rm --force "$name"
        fi
        if $had_old; then
            docker rename "$old" "$name"
            docker start "$name"
        fi
        exit 1
    fi
    if $had_old; then
        docker rm "$old"
    fi
fi

dump=$(mktemp "$target/proof/.schema-XXXXXXXX")
trap 'rm -f -- "$dump"' EXIT
pg_dump --schema-only --schema=public --exclude-table=public.alembic_version \
    --no-owner --no-privileges --no-comments > "$dump"
"$tools/venv/bin/python" ci/schema_digest.py "$schema" "$dump"
mv -- "$dump" "$target/proof/$role-$release.sql"
curl --fail --silent --show-error "$health"
printf '\nServing revision %s using %s at %s\n' "$release" "$MRM_REVISION" "$health"
