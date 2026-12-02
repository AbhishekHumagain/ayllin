#!/usr/bin/env bash
# Only operates on the ayllin Compose project. Existing VPS stacks are never stopped/pruned.
set -euo pipefail
umask 077
cd "$(dirname "$0")"
sha="${1:?Supply the full commit SHA}"
[[ "$sha" =~ ^[a-f0-9]{40}$ ]] || { echo 'Invalid commit SHA' >&2; exit 2; }
[[ -f .env ]] || { echo 'Create the private .env before deploying.' >&2; exit 2; }
[[ "$(stat -c %a .env)" == 600 ]] || { echo '.env must have mode 600.' >&2; exit 2; }
exec 9>.deploy.lock
flock -n 9 || { echo 'An Ayllin deployment is already running.' >&2; exit 3; }
previous_image="$(sed -n 's/^AYLLIN_IMAGE=//p' .env)"
[[ "$previous_image" =~ ^ghcr\.io/abhishekhumagain/ayllin:[a-f0-9]{40}$ ]] || { echo 'Invalid current image configuration.' >&2; exit 2; }
export AYLLIN_IMAGE="ghcr.io/abhishekhumagain/ayllin:$sha"
compose=(docker compose --project-name ayllin --env-file .env -f compose.yaml)
"${compose[@]}" config --quiet
"${compose[@]}" pull ayllin-api ayllin-worker
"${compose[@]}" up -d --wait --wait-timeout 120 ayllin-db
mkdir -p backups
backup="backups/before-$(date -u +%Y%m%dT%H%M%SZ)-$sha.dump"
"${compose[@]}" exec -T ayllin-db pg_dump -U ayllin -d ayllin --format=custom > "$backup"
[[ -s "$backup" ]] || { echo 'Database backup failed.' >&2; exit 4; }
# Limit this update to the app pair; PostgreSQL and unrelated projects are retained.
if "${compose[@]}" up -d --no-deps --wait --wait-timeout 180 ayllin-api ayllin-worker; then
    # Persist only the image tag, without sourcing or printing the secret environment file.
    temporary="$(mktemp .env.XXXXXX)"
    sed "s|^AYLLIN_IMAGE=.*|AYLLIN_IMAGE=$AYLLIN_IMAGE|" .env > "$temporary"
    chmod 600 "$temporary"
    mv "$temporary" .env
    printf '%s\n' "$sha" > .deployed-sha
    echo "Ayllin deployment healthy: $sha"
else
    echo 'Ayllin health check failed; restoring the previous app image.' >&2
    export AYLLIN_IMAGE="$previous_image"
    "${compose[@]}" up -d --no-deps --wait --wait-timeout 180 ayllin-api ayllin-worker
    echo 'Previous image restored. Database was not rewound; inspect the failed release.' >&2
    exit 5
fi
