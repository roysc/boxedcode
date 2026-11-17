#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
version="${1:-2.2.5}"
exec podman build \
    --pull=always \
    --build-arg "OPENCODE_VERSION=$version" \
    --tag "localhost/opencode-dev:$version" \
    --file Containerfile .
