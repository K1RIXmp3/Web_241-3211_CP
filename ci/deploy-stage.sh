#!/usr/bin/env bash
set -euo pipefail

image=${1:?Pass the published Docker Hub image by digest}
repository=${MRM_REGISTRY_IMAGE:?Set the approved Docker Hub repository}
if [[ $image != "$repository"@sha256:* || ! ${image##*@sha256:} =~ ^[0-9a-f]{64}$ ]]; then
    printf 'Expected the approved Docker Hub repository and an immutable digest\n' >&2
    exit 2
fi

if [[ $(hostname -s) != mrm-stage || $(id -un) != mrm-ci ]]; then
    printf 'Run deployment on MRM-STAGE as the dedicated CI user\n' >&2
    exit 2
fi
docker info --format '{{json .SecurityOptions}}' | grep -q '"name=rootless"'

source_dir=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)
target=$HOME/mrm-stage
mkdir -p "$target/docker"
if [[ ! -r $target/.env ]]; then
    printf 'Configure the protected stage environment file: %s/.env\n' "$target" >&2
    exit 2
fi

exec 9>"$target/deploy.lock"
flock -w 90 9
for relative in docker-compose.yaml docker-compose.stage.yaml docker/01-create-app-role.sh; do
    if ! cmp -s "$source_dir/$relative" "$target/$relative"; then
        install -m 0644 "$source_dir/$relative" "$target/$relative"
    fi
done

export MRM_STAGE_IMAGE=$image
cd "$target"
compose=(docker compose -p mrm-stage -f docker-compose.yaml -f docker-compose.stage.yaml)
"${compose[@]}" config --quiet
"${compose[@]}" pull app db
"${compose[@]}" up -d --no-build --wait --wait-timeout 120
"${compose[@]}" ps
curl --fail --silent --show-error http://192.168.163.22:8001/healthz
printf '\nDeployed image: %s\n' "$image"
