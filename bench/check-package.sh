#!/usr/bin/env bash
# Build and exercise the release from an isolated source tree, without models.
set -euo pipefail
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
    assert {"ambient/assets.json", "ambient/ui/Main.qml", "ambient/ui/ambient.svg", "ambient/ui/Style.js"} <= shipped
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
unset AMBIENT_CONFIG DISPLAY WAYLAND_DISPLAY I3SOCK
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
