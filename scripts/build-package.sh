#!/bin/sh
# Run from a clean checkout. The archive layout is shared by CI and HACS releases.
set -eu
cd "$(dirname "$0")/.."
root=$(pwd)
(
  cd frontend
  npm ci
  npm run check
  npm run build
)
cd custom_components/smart_scale
test -s frontend/smart-scale-panel.js
# A fresh archive prevents deleted files from surviving a repeat build.
outdir=$(mktemp -d)
trap 'rm -rf "$outdir"' EXIT
zip -qr "$outdir/smart_scale.zip" . -x '*__pycache__*' '*.pyc' '*.map' '.DS_Store'
mv "$outdir/smart_scale.zip" "$root/smart_scale.zip"
