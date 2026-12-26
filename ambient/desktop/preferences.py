"""Personal TOML edits and private, layout-specific calibration storage."""

import hashlib
import json
import os
import re
import tempfile
from dataclasses import asdict
from pathlib import Path

import tomlkit

from ..config import STARTER, Config, change, write_settings
from .mapping import GazeMap


def screen_names(screens):
    n = len(screens)
    if n == 1:
        return ["center"]
    if n == 2:
        return ["left", "right"]
    if n == 3:
        return ["left", "center", "right"]
    return [f"screen{i + 1}" for i in range(n)]


def use_layout(text, screens):
    """Pair existing logical names with the physical layout, in reading order."""
    document = tomlkit.parse(text)
    old = document.get("centers", {})
    previous = list(document.get("outputs", {}))
    names = (
        sorted(old, key=old.get) if len(old) == len(screens) else screen_names(screens)
    )
    if not old and len(previous) == len(screens):
        names = previous
    if old and len(old) != len(screens):
        # Yaw-only replay still needs distinct example angles. Live gaze
        # calibration is a separate map and never uses these numbers.
        step = min(25, 300 / len(screens))
        document["centers"] = {
            name: (i - (len(names) - 1) / 2) * step for i, name in enumerate(names)
        }
    document["outputs"] = {name: s.name for name, s in zip(names, screens)}
    proposed = tomlkit.dumps(document)
    Config(proposed)
    return proposed


class Preferences:
    def __init__(self, path, screens, profile=None, *, defaults=False):
        self.path = path
        self.saved = (
            path.read_text(encoding="utf-8") if not defaults and path.exists() else None
        )
        self.text = self.saved if self.saved is not None else STARTER
        self.config = Config(self.text)
        if not (self.config.base.keys() & {"outputs", "centers"}):
            self.text = use_layout(self.text, screens)
            self.config = Config(self.text)
        self.select(profile or self.config.default)

    def select(self, profile):
        self.router, self.outputs = self.config.select(profile)
        self.profile = profile

    def matches(self, screens):
        return set(self.outputs.values()) == {s.name for s in screens}

    def add_profile(self, name):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", name) or name == "base":
            raise ValueError("Use 1–32 letters, numbers, hyphens or underscores.")
        if name in self.config.profiles:
            raise ValueError("You already have a profile with that name.")
        doc = tomlkit.parse(self.text)
        if "profiles" not in doc:
            doc["profiles"] = tomlkit.table()
        doc["profiles"][name] = tomlkit.table()
        self.commit(tomlkit.dumps(doc), name)

    def edit(self, assignments=None, removals=(), *, layout=None, default=None):
        proposed = self.text
        if layout:
            proposed = use_layout(proposed, layout)
        if assignments or removals:
            entries = [
                f"{k}={json.dumps(v, ensure_ascii=False)}"
                for k, v in (assignments or {}).items()
            ]
            proposed = change(proposed, self.profile, entries, removals)
        if default is not None:
            proposed = change(
                proposed, "base", [f"default_profile={json.dumps(default)}"], []
            )
        self.commit(proposed, self.profile)

    def commit(self, proposed, profile):
        config = Config(proposed)
        config.select(profile)
        try:
            write_settings(self.path, self.saved, proposed)
        except (ValueError, FileExistsError, FileNotFoundError) as exc:
            raise ValueError(
                "Settings changed on disk. Use Reload from disk in Settings → Profiles."
            ) from exc
        self.saved = self.text = proposed
        self.config = config
        self.select(profile)


def data_path():
    home = os.environ.get("XDG_DATA_HOME") or Path.home() / ".local/share"
    return Path(home) / "ambient"


def calibration_path(config, screens, camera):
    # Multiple desks and camera resolutions can coexist. Replugging an
    # unchanged setup restores its map without overwriting another one.
    signature = json.dumps(
        [str(config.resolve()), [asdict(s) for s in screens], camera],
        sort_keys=True,
        separators=(",", ":"),
    )
    key = hashlib.sha256(signature.encode()).hexdigest()[:24]
    return data_path() / "calibration" / f"{key}.json"


def store_map(path, model):
    data = json.dumps({"version": 2, "map": model.dump()}, allow_nan=False)
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    fd, name = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(data)
        os.replace(name, path)
    finally:
        Path(name).unlink(missing_ok=True)


def load_map(path, screens):
    if not path.is_file():
        return None
    try:
        doc = json.loads(path.read_text(encoding="utf-8"))
        if doc["version"] == 2:
            return GazeMap.load(doc["map"], screens)
    except (ValueError, KeyError, TypeError, OverflowError):
        pass
    raise ValueError("Saved gaze map is unreadable. Calibrate again for this setup.")
