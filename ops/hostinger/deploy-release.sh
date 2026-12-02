#!/usr/bin/env bash
# Root-owned narrow deployment entry point for the dedicated CI account.
set -euo pipefail
umask 077
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
unset DOCKER_HOST DOCKER_CONTEXT DOCKER_TLS_VERIFY DOCKER_CERT_PATH COMPOSE_FILE COMPOSE_PROFILES COMPOSE_PROJECT_NAME COMPOSE_ENV_FILES
[[ $# == 1 && "$1" =~ ^[a-f0-9]{40}$ ]] || { echo 'A full commit SHA is required.' >&2; exit 2; }
IFS= read -r registry_user
IFS= read -r registry_token
[[ "$registry_user" =~ ^[a-zA-Z0-9_.-]+(\[bot\])?$ ]] || { echo 'Invalid registry user' >&2; exit 2; }
[[ -n "$registry_token" ]] || { echo 'Registry token missing' >&2; exit 2; }
export DOCKER_CONFIG
DOCKER_CONFIG="$(mktemp -d /tmp/ayllin-registry.XXXXXX)"
trap 'rm -rf "$DOCKER_CONFIG"' EXIT
printf '%s' "$registry_token" | docker login ghcr.io --username "$registry_user" --password-stdin >/dev/null
unset registry_token
/opt/ayllin/deploy.sh "$1"
