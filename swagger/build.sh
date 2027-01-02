#!/usr/bin/env bash
# Copies the Swagger UI files that /api/docs needs into OUT_DIR.
#
# Used by the Dockerfile (stage swagger-build) and by CI job web-and-browser.
# The npm install runs with --ignore-scripts, so no package install script runs (the
# swagger-ui-dist dependency @scarf/scarf has one that sends a telemetry request).
# Versions are pinned in package.json and package-lock.json.
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
out="${1:?usage: build.sh OUT_DIR}"
work="$(mktemp -d)"
trap 'rm -rf "$work"' EXIT
cp "$here/package.json" "$here/package-lock.json" "$work/"
(cd "$work" && npm ci --ignore-scripts --no-audit --no-fund)
dist="$work/node_modules/swagger-ui-dist"
mkdir -p "$out"
cp "$dist/swagger-ui.css" "$dist/swagger-ui-bundle.js" "$dist/LICENSE" "$here/swagger-init.js" "$out/"
echo "Swagger UI files written to $out"
