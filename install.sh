#!/usr/bin/env bash
# Install or update this checkout for the current user. Never start the app.
set -euo pipefail

ambient_usage() {
    cat <<'EOF'
Usage: ./install.sh [--no-models] [--no-launcher]

Install Ambient with uv and Python 3.12 for this account.
  --no-models     Skip the 3.8 MB gaze model. Get it later in the app.
  --no-launcher   Leave the application menu unchanged.
  -h, --help      Show this help.
EOF
}

models=true
launcher=true
for arg in "$@"; do
    case "$arg" in
        --no-models) models=false ;;
        --no-launcher) launcher=false ;;
        -h|--help) ambient_usage; exit 0 ;;
        *) ambient_usage >&2; exit 2 ;;
    esac
done

if ! command -v uv >/dev/null; then
    echo 'Install uv or follow the Python environment instructions in README.md.' >&2
    exit 1
fi
cd -- "$(dirname -- "$0")"
echo 'Installing Ambient for this account. Camera and microphone stay off.'
uv tool install --python 3.12 --reinstall-package ambient-local .
app="$(uv tool dir --bin)/ambient"
printf '\nRun %q to open Ambient.\n' "$app"

# A blocked download should still leave a usable app and a clear retry command.
status=0
if "$launcher"; then
    if "$app" launcher install; then
        echo 'You can also open Ambient from the application menu.'
    else
        printf 'The app is installed. To retry menu setup, run %q launcher install\n' "$app" >&2
        status=1
    fi
fi
if "$models"; then
    echo 'Checking the 3.8 MB gaze model and downloading it if missing.'
    if ! "$app" models get gaze; then
        printf 'Gaze setup is incomplete. Check Settings → Devices or retry with %q models get gaze\n' "$app" >&2
        status=1
    fi
fi
printf '\n'
"$app" doctor
exit "$status"
