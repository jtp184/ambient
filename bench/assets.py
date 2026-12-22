"""Verify benchmark fixtures locally. Network access requires --fetch."""

import argparse
import hashlib
import json
import os
import tarfile
import tempfile
import urllib.request
from pathlib import Path

FILES = json.loads(Path(__file__).with_name("assets.json").read_text())
FACE = {"face.task", "face.jpg"}
PIPER = {"piper.onnx", "piper.onnx.json"}
ASR = {key for key in FILES if key.startswith("sherpa-")}
SPEECH = PIPER | ASR | {"vad.onnx"}
GROUPS = {
    "integrated": FACE | SPEECH,
    "vision": FACE | {"gesture.task", "thumb.jpg"},
    "objects": {k for k in FILES if k.endswith(".tflite")} | {"pets.jpg"},
    "gaze": FACE | {k for k in FILES if k.endswith("_gaze.onnx")},
    "feedback": PIPER | ASR,
    "wake": PIPER | {"hey_jarvis.onnx"},
    "address": SPEECH | {"hey_jarvis.onnx"},
    "endpoints": SPEECH,
    "all": set(FILES),
}


def state(path, meta):
    if not path.exists():
        return "missing"
    if not path.is_file() or path.stat().st_size != meta["size"]:
        return "mismatch"
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return "ok" if digest == meta["sha256"] else "mismatch"


def install(root, key, source):
    meta = FILES[key]
    path = root / key
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("Asset outside lab directory")
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as out:
            remaining = meta["size"] + 1
            while remaining:
                data = source.read(min(remaining, 1024 * 1024))
                if not data:
                    break
                remaining -= len(data)
                out.write(data)
        if state(Path(name), meta) != "ok":
            raise ValueError(f"Unexpected contents for {key}")
        os.link(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def extract(root, stream, keys):
    remaining = set(keys)
    with tarfile.open(fileobj=stream, mode="r|bz2") as archive:
        for member in archive:
            if member.name not in remaining:
                continue
            if not member.isfile() or member.size != FILES[member.name]["size"]:
                raise ValueError("Unexpected archive member")
            with archive.extractfile(member) as source:
                install(root, member.name, source)
            remaining.remove(member.name)
            if not remaining:
                break
    if remaining:
        raise ValueError(f"Missing archive members: {sorted(remaining)}")


def check(root, keys, fetch=False):
    jobs = {}
    for key in sorted(keys):
        if state(root / key, FILES[key]) == "missing" and fetch:
            jobs.setdefault(FILES[key]["url"], []).append(key)
    for url, names in jobs.items():
        with urllib.request.urlopen(url, timeout=60) as response:
            if url.endswith(".tar.bz2"):
                extract(root, response, names)
            else:
                install(root, names[0], response)
    results = {key: state(root / key, FILES[key]) for key in sorted(keys)}
    for key, status in results.items():
        print(status, key)
    return all(status == "ok" for status in results.values())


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
