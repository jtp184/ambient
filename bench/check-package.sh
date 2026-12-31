#!/usr/bin/env bash
# Build and exercise the release from an isolated source tree, without models.
set -euo pipefail
if (( $# > 1 )); then
    echo "Usage: $0 [new-release-directory]" >&2
    exit 2
fi
release=
if (( $# )); then
    release=$(realpath -m -- "$1")
    if [[ -e "$release" ]]; then
        echo "Choose a new directory for the verified release files." >&2
        exit 2
    fi
fi
mkdir -p .lab
export UV_CACHE_DIR="$PWD/.lab/cache"
work=$(mktemp -d "$PWD/.lab/package.XXXXXXXX")
trap 'rm -rf -- "$work"' EXIT
uv build --out-dir "$work/dist"
python - "$work/dist" <<'PY'
from pathlib import Path
import sys,tarfile,zipfile
directory=Path(sys.argv[1])
with tarfile.open(next(directory.glob("*.tar.gz"))) as src, zipfile.ZipFile(next(directory.glob("*.whl"))) as wheel:
    shipped = set(wheel.namelist())
    assert {"ambient/assets.json", "ambient/diagnostics.py", "ambient/ui/Main.qml",
            "ambient/ui/ambient.svg", "ambient/ui/Style.js", "ambient/ui/Setup.js",
            "ambient/ui/SetupWizard.qml", "ambient/ui/DeviceInputs.qml", "ambient/ui/Phrases.qml",
            "ambient/ui/ModelChoices.qml", "ambient/ui/DisplaySettings.qml", "ambient/ui/GazeResponse.qml",
            "ambient/ui/CommandLibrary.qml", "ambient/ui/PhraseEditor.qml",
            "ambient/effects.py", "ambient/desktop/destinations.py",
            "ambient/feedback.py", "ambient/desktop/playback.py", "ambient/ui/SoundSettings.qml",
            "ambient/ui/CalibrationPlot.qml", "ambient/ui/GazeRing.qml", "ambient/ui/DisplayMap.qml",
            "ambient/ui/WorkspaceCamera.qml", "ambient/ui/InputSpectrum.qml",
            "ambient/desktop/workspace.py", "ambient/desktop/reticle.py", "ambient/desktop/spectrum.py",
            "ambient/ui/Whistles.qml", "ambient/ui/MelodyEditor.qml",
            "ambient/ui/WhistleMatch.qml", "ambient/ui/WhistlePlot.qml",
            "ambient/ui/CalibrationReticle.qml", "ambient/ui/ReticleKey.qml",
            "ambient/ui/WhistleGuide.qml", "ambient/ui/WhistleCue.qml",
            "ambient/desktop/whistle_calibration.py", "ambient/ui/HandAction.qml",
            "ambient/ui/HandView.qml", "ambient/ui/CameraPreview.qml", "ambient/ui/PoseCard.qml",
            "ambient/ui/GuideAudio.qml",
            "ambient/ui/HandCalibration.qml", "ambient/ui/HandCommands.qml", "ambient/desktop/hands.py",
            "ambient/ui/VoiceCalibration.qml", "ambient/ui/WhistlePractice.qml", "ambient/ui/KeyCheck.qml",
            "ambient/ui/ActionCalibration.qml", "ambient/ui/CommandPanel.qml",
            "ambient/ui/CalibrationBoard.qml", "ambient/ui/ScoreRow.qml",
            "ambient/ui/GazeCalibration.qml", "ambient/ui/Nicknames.qml", "ambient/ui/PhraseScope.qml"} <= shipped
    assert not shipped.intersection({"ambient/ui/Setup.qml", "ambient/ui/Notes.qml", "ambient/desktop/notes.py",
                                     "ambient/desktop/dictation.py", "ambient/desktop/desk_scene.py",
                                     "ambient/ui/SceneDisplays.qml", "ambient/ui/SceneView.qml",
                                     "ambient/ui/SceneLandmarks.qml", "ambient/desktop/scene_controls.py",
                                     "ambient/desktop/splats.py", "ambient/desktop/depth.py",
                                     "ambient/ui/Welcome.qml", "ambient/ui/TourDemo.qml"})
    assert not any(name.startswith(("bench/", "tests/")) for name in shipped)
    for name in [*src.getnames(),*wheel.namelist()]:
        if '.lab' in Path(name).parts or name.endswith(('.onnx','.task','.tflite','.gguf')):
            raise SystemExit(f"Unexpected artifact: {name}")
PY
uv venv --python 3.12 "$work/env"
source "$work/env/bin/activate"
uv pip install "$work"/dist/*.whl
uv pip check
cd "$work"
export XDG_CONFIG_HOME="$work/config" XDG_DATA_HOME="$work/data" XDG_RUNTIME_DIR="$work/run"
export AMBIENT_MODELS="$work/models" QT_QPA_PLATFORM=offscreen QT_QUICK_BACKEND=software
mkdir -m 700 "$XDG_RUNTIME_DIR"
unset AMBIENT_CONFIG DISPLAY WAYLAND_DISPLAY I3SOCK XDG_SESSION_TYPE PYTHONPATH
ambient --version
ambient doctor --json >checks.json
python - <<'PY'
import json
from importlib.metadata import version
from pathlib import Path

data = json.loads(Path("checks.json").read_text())
assert data["version"] == version("ambient-local")
assert data["session"] == "headless" and data["settings"] == "defaults"
assert set(data["models"].values()) == {"missing"}
assert set(data["models"]) == {"gaze", "voice", "hands", "speech"}
assert not Path(data["config"]).exists() and not Path("models").exists()
PY
ambient config init
ambient config check
python - <<'PY'
from importlib.util import find_spec
from pathlib import Path
from PySide6.QtCore import QTimer
from ambient.config import user_path
from ambient.desktop import app

for name in ("bench", "zmq", "piper_tts", "vosk"):
    assert find_spec(name) is None, name
assert (app.UI / "Main.qml").is_file()
original = app.Bridge
class Smoke(original):
    def __init__(self, *args):
        super().__init__(*args)
        QTimer.singleShot(350, app.QCoreApplication.instance().quit)
assert not Path("models").exists()
app.Bridge = Smoke
assert app.launch(user_path(), None) == 0
assert not Path("models").exists()
PY
uv pip install pytest pyzmq
tar -xzf dist/*.tar.gz
cd ambient_local-*/
# An upgrade can leave old Python and QML files in the checkout's build
# directory. A direct wheel build must match the clean release in that case.
mkdir -p build/lib/ambient/{desktop,ui}
touch build/lib/ambient/desktop/splats.py build/lib/ambient/ui/SceneView.qml
uv build --wheel --out-dir "$work/upgrade"
python - "$work" <<'PY'
from pathlib import Path
import sys, zipfile

def files(folder):
    with zipfile.ZipFile(next((Path(sys.argv[1]) / folder).glob("*.whl"))) as wheel:
        return {p: wheel.read(p) for p in wheel.namelist() if p.startswith("ambient/")}

assert files("upgrade") == files("dist"), "Stale build files changed the installed app"
PY
# Ensure the wheel supplies ambient, while the source supplies the tests and fixtures.
mv ambient source_copy
python -m pytest -q
python -m bench replay <bench/examples/example.jsonl >results.jsonl
python - <<'PY'
import json
from pathlib import Path
rows=Path("results.jsonl").read_text().splitlines()
assert json.loads(rows[-1])["preview"]=={"action":"move","output":"center","destination":"left"}
PY
if [[ -n "$release" ]]; then
    mkdir -p -- "$(dirname -- "$release")"
    mkdir -- "$release"
    cp -- "$work"/dist/*.whl "$work"/dist/*.tar.gz "$release/"
    (cd "$release" && sha256sum -- *.whl *.tar.gz >SHA256SUMS && sha256sum --check SHA256SUMS)
    echo "Verified release files in $release"
fi
