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
    for name in [*src.getnames(),*wheel.namelist()]:
        if '.lab' in Path(name).parts or name.endswith(('.onnx','.task','.tflite','.gguf')):
            raise SystemExit(f"Unexpected artifact: {name}")
PY
uv venv --python 3.12 "$work/env"
source "$work/env/bin/activate"
uv pip install "$work"/dist/*.whl pytest
cd "$work"
tar -xzf dist/*.tar.gz
cd ambient_local-*/
# Ensure the wheel supplies ambient, while the source supplies the tests and fixtures.
mv ambient source_copy
python -m pytest -q
ambient replay --config example.toml <example.jsonl >results.jsonl
python - <<'PY'
import json
from pathlib import Path
rows=Path("results.jsonl").read_text().splitlines()
assert json.loads(rows[-1])["preview"]=={"action":"move","output":"center","destination":"left"}
PY
