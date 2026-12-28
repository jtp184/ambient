"""Verify benchmark fixtures locally. Network access requires --fetch."""

import argparse
import json
import tarfile
import urllib.request
from pathlib import Path

from ambient import models

FILES = models.FILES | json.loads(Path(__file__).with_name("assets.json").read_text())


def check(root, keys, fetch=False):
    return models.check(root, keys, fetch, manifest=FILES)


def install(root, key, source):
    return models.install(root, key, source, manifest=FILES)


__all__ = ["FILES", "GROUPS", "check", "install", "urllib"]

FACE = {"face.task", "face.jpg"}
PIPER = {"piper.onnx", "piper.onnx.json"}
ASR = {key for key in FILES if key.startswith("sherpa-")}
SPEECH = PIPER | ASR | {"vad.onnx"}
GROUPS = {
    "integrated": FACE | SPEECH,
    "vision": FACE | {"gesture.task", "thumb.jpg"},
    "depth": models.GROUPS["depth"] | {"face.jpg", "thumb.jpg", "pets.jpg"},
    "objects": {k for k in FILES if k.endswith(".tflite")} | {"pets.jpg"},
    "gaze": FACE | {k for k in FILES if k.endswith("_gaze.onnx")},
    "feedback": PIPER | ASR,
    "wake": PIPER | {"hey_jarvis.onnx"},
    "address": SPEECH | {"hey_jarvis.onnx"},
    "endpoints": SPEECH,
    "whistles": {key for key in FILES if key.startswith("whistles/")},
    "all": set(FILES),
}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("trial", choices=sorted(GROUPS))
    p.add_argument("--directory", type=Path, default=Path(".lab"))
    p.add_argument("--fetch", action="store_true", help="download missing files only")
    args = p.parse_args()
    try:
        raise SystemExit(
            0 if check(args.directory, GROUPS[args.trial], args.fetch) else 1
        )
    except (OSError, ValueError, tarfile.TarError) as exc:
        p.error(str(exc))
