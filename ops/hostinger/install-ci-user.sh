#!/usr/bin/env bash
# Run once from the VPS web console after reviewing this script.
set -euo pipefail
export PATH=/usr/sbin:/usr/bin:/sbin:/bin
[[ "$(id -u)" == 0 ]] || { echo 'Run this installer as root.' >&2; exit 2; }
[[ -f /opt/ayllin/deploy-release.sh ]] || { echo 'Install the Ayllin deployment bundle first.' >&2; exit 2; }
if ! id ayllin-ci >/dev/null 2>&1; then
    useradd --create-home --shell /bin/bash ayllin-ci
fi
if id -nG ayllin-ci | tr ' ' '\n' | grep -Eq '^(docker|sudo|admin|root)$'; then
    echo 'The ayllin-ci account must not belong to Docker or administrative groups.' >&2
    exit 2
fi
install -d -m 700 -o ayllin-ci -g ayllin-ci /opt/ayllin-runner
chown root:root /opt/ayllin /opt/ayllin/*.sh /opt/ayllin/*.py /opt/ayllin/compose.yaml
chmod 700 /opt/ayllin
chmod 700 /opt/ayllin/*.sh
entry="$(mktemp /etc/sudoers.d/ayllin.XXXXXX)"
trap 'rm -f "$entry"' EXIT
printf '%s\n' 'ayllin-ci ALL=(root) NOPASSWD: /opt/ayllin/deploy-release.sh *' > "$entry"
chmod 440 "$entry"
visudo -cf "$entry"
install -m 440 -o root -g root "$entry" /etc/sudoers.d/ayllin-deploy
printf '%s\n' 'Dedicated runner account prepared, without Docker-group membership.'
