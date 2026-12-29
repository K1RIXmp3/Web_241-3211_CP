#!/usr/bin/env bash
set -euo pipefail

dir=$PWD/mrm-release
mkdir -p "$dir"
image=$(docker image inspect --format '{{.Id}}' "$MRM_IMAGE")
test "$(docker image inspect --format '{{index .Config.Labels "org.opencontainers.image.revision"}}' "$image")" = "$MRM_REVISION"
printf '%s\n' "$image" > "$dir/image-id.txt"
printf '%s\n' "$MRM_REVISION" > "$dir/revision.txt"
docker image save "$MRM_IMAGE" | gzip -1 > "$dir/image.tar.gz"
(cd "$dir"; sha256sum image.tar.gz > image.tar.gz.sha256)
printf '%s\n' "##teamcity[publishArtifacts 'mrm-release => mrm-release']"
