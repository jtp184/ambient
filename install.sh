#!/usr/bin/env bash
# Install the current checkout and its camera model into the user's environment.
set -euo pipefail
if [[ $# -ne 0 ]]; then
    echo 'Usage: ./install.sh' >&2
    exit 2
fi
if ! command -v uv >/dev/null; then
    echo 'Install uv or follow the Python environment instructions in README.md.' >&2
    exit 1
fi
cd -- "$(dirname -- "$0")"
echo 'Installing Ambient and its 3.8 MB gaze model for this account.'
uv tool install --python 3.12 --reinstall-package ambient-local .
app="$(uv tool dir --bin)/ambient"
"$app" launcher install
"$app" models get gaze
echo "Open Ambient from the application menu or run $app"
