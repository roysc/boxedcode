#!/usr/bin/env bash
set -euo pipefail
podman machine ssh 'bash -s' <<'VM'
set -euo pipefail
variables=()
for variable in HTTP_PROXY HTTPS_PROXY http_proxy https_proxy NO_PROXY no_proxy; do
    if [[ -v "$variable" ]]; then
        variables+=("$variable")
    fi
done
if ((${#variables[@]} == 0)); then
    echo 'No VM proxy variables found' >&2
    exit 1
fi
systemctl --user import-environment "${variables[@]}"
systemctl --user restart podman.service
VM
