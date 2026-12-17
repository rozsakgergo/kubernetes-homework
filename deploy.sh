#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if ! command -v helm >/dev/null 2>&1; then
  echo "A Helm nem található a PATH-ban." >&2
  exit 1
fi
ns=azrs9p
release=webapp
helm upgrade --install "$release" ./helm/azrs9phw \
  --namespace "$ns" --create-namespace --wait --timeout 5m "$@"
helm status "$release" --namespace "$ns"
