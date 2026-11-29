#!/bin/sh
# Run the fastfetch-dependent tests against several official fastfetch release binaries.
# Downloads from github.com/fastfetch-cli/fastfetch/releases into a temp dir (x86_64 Linux only).
#   ./scripts/compat-matrix.sh               default version list
#   ./scripts/compat-matrix.sh 2.15.0 2.40.0
set -eu
VERSIONS="${*:-2.15.0 2.20.0 2.30.0 2.40.0 2.50.1 2.60.0}"
ROOT=$(cd "$(dirname "$0")/.." && pwd)
TMP=$(mktemp -d)
trap 'rm -rf "$TMP"' EXIT
for v in $VERSIONS; do
    mkdir -p "$TMP/$v"
    if ! curl -fsSL -o "$TMP/$v/ff.tar.gz" \
        "https://github.com/fastfetch-cli/fastfetch/releases/download/$v/fastfetch-linux-amd64.tar.gz"; then
        echo "$v: download failed"; continue
    fi
    tar -xzf "$TMP/$v/ff.tar.gz" -C "$TMP/$v"
    bin=$(dirname "$(find "$TMP/$v" -type f -name fastfetch | head -n1)")
    printf '%s: ' "$v"
    if PATH="$bin:$PATH" python3 -m pytest -q -k "fastfetch or list_logos" "$ROOT/tests" >"$TMP/$v/log" 2>&1; then
        echo "ok"
    else
        echo "FAILED (see output below)"; tail -n 20 "$TMP/$v/log"
    fi
done
