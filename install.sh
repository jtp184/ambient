#!/usr/bin/env bash
# Install or update this checkout for the current user. Never start the app.
set -euo pipefail

ambient_usage() {
    cat <<'EOF'
Usage: ./install.sh [--gaze-model | --no-models] [--no-launcher] [--clear-config] [--clear-cache]

Install Ambient with uv and Python 3.12 for this account.
  --gaze-model    Also download the 3.8 MB gaze model.
  --no-models     Choose models in the setup wizard (default).
  --no-launcher   Leave the application menu unchanged.
  --clear-config  Delete the active configuration file and reset first-run setup.
  --clear-cache   Delete Ambient's XDG cache, including its default model store.
  -h, --help      Show this help.
EOF
}

models=false
launcher=true
clear_config=false
clear_cache=false
for arg in "$@"; do
    case "$arg" in
        --gaze-model) models=true ;;
        --no-models) models=false ;;
        --no-launcher) launcher=false ;;
        --clear-config) clear_config=true ;;
        --clear-cache) clear_cache=true ;;
        -h|--help) ambient_usage; exit 0 ;;
        *) ambient_usage >&2; exit 2 ;;
    esac
done

if ! command -v uv >/dev/null; then
    echo 'Install uv or follow the Python environment instructions in README.md.' >&2
    exit 1
fi
echo 'Installing Ambient for this account. Camera and microphone stay off.'
(cd -- "$(dirname -- "$0")" && uv tool install --python 3.12 --reinstall-package ambient-local .)
app="$(uv tool dir --bin)/ambient"

if "$clear_config"; then
    config_path=$("$app" config path)
    if [[ -z "$config_path" ]]; then
        echo 'Ambient did not report a configuration path.' >&2
        exit 1
    fi
    printf 'Removing configuration at %q\n' "$config_path"
    data_path="${XDG_DATA_HOME:-$HOME/.local/share}/ambient"
    rm -f -- "$config_path" "$data_path/setup-complete" "$data_path/tour-complete"
fi
if "$clear_cache"; then
    cache_path="${XDG_CACHE_HOME:-$HOME/.cache}/ambient"
    printf 'Removing cache at %q\n' "$cache_path"
    rm -rf -- "$cache_path"
fi
printf '\nRun %q to open Ambient.\n' "$app"
echo 'Choose local models in setup or Settings → Devices.'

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
