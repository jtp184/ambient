"""Pinned CPU models. Verification is local and downloads are always explicit."""

import hashlib
import json
import os
import tarfile
import tempfile
import urllib.request
from pathlib import Path

FILES = json.loads(Path(__file__).with_name("assets.json").read_text())
ASR = {key for key in FILES if key.startswith("sherpa-")}
SPEECH_MODEL = "vits-piper-en_US-libritts_r-medium-int8"
GROUPS = {
    "gaze": {"face.task"},
    "voice": ASR | {"vad.onnx"},
    "hands": {"gesture.task"},
    "speech": {key for key in FILES if key.startswith(SPEECH_MODEL + "/")},
}
GROUPS["all"] = set.union(*GROUPS.values())


def directory():
    if name := os.environ.get("AMBIENT_MODELS"):
        return Path(name).expanduser()
    home = os.environ.get("XDG_CACHE_HOME") or Path.home() / ".cache"
    return Path(home) / "ambient" / "models"


def state(path, meta):
    if not path.exists():
        return "missing"
    if not path.is_file() or path.stat().st_size != meta["size"]:
        return "mismatch"
    with path.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    return "ok" if digest == meta["sha256"] else "mismatch"


def install(root, key, source, manifest=FILES):
    meta = manifest[key]
    path = root / key
    if not path.resolve().is_relative_to(root.resolve()):
        raise ValueError("Asset outside model directory")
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


def extract(root, stream, keys, manifest):
    remaining = set(keys)
    with tarfile.open(fileobj=stream, mode="r|bz2") as archive:
        for member in archive:
            if member.name not in remaining:
                continue
            if not member.isfile() or member.size != manifest[member.name]["size"]:
                raise ValueError("Unexpected archive member")
            with archive.extractfile(member) as source:
                install(root, member.name, source, manifest)
            remaining.remove(member.name)
            if not remaining:
                break
    if remaining:
        raise ValueError(f"Missing archive members: {sorted(remaining)}")


class Progress:
    """Count input bytes without caching the archive in memory."""

    def __init__(self, response, report):
        self.response = response
        self.report = report
        self.total = int(response.headers.get("Content-Length") or 0)
        self.done = 0

    def read(self, n):
        data = self.response.read(n)
        self.done += len(data)
        self.report(self.done, self.total)
        return data


def verify(root, keys, fetch=False, progress=None, manifest=FILES):
    results = {key: state(root / key, manifest[key]) for key in sorted(keys)}
    jobs = {}
    for key, status in results.items():
        if status == "missing" and fetch:
            jobs.setdefault(manifest[key]["url"], []).append(key)
    for url, names in jobs.items():
        with urllib.request.urlopen(url, timeout=60) as response:
            source = Progress(response, progress) if progress else response
            if url.endswith(".tar.bz2"):
                extract(root, source, names, manifest)
            else:
                install(root, names[0], source, manifest)
        results.update(dict.fromkeys(names, "ok"))
    return results


def check(root, keys, fetch=False, manifest=FILES):
    results = verify(root, keys, fetch, manifest=manifest)
    for key, status in results.items():
        print(status, key)
    return all(status == "ok" for status in results.values())
