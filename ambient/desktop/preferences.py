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
from .destinations import positions
from .mapping import GazeMap


def use_layout(text, screens):
    """Pair existing logical names with the physical layout, in reading order."""
    document = tomlkit.parse(text)
    old = document.get("centers", {})
    previous = list(document.get("outputs", {}))
    names = sorted(old, key=old.get) if len(old) == len(screens) else positions(screens)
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

    @property
    def explicit(self):
        if self.profile == "base":
            return self.config.base
        return self.config.profiles[self.profile]

    def cue_edits(self):
        cues = self.explicit.get("cues", {})
        return [f"cues.{key}" for key in ("volume", "style") if key in cues] + [
            f"cues.{table}.{event}"
            for table in ("sounds", "enabled")
            for event in cues.get(table, {})
        ]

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


def preview_path(prefs, screens):
    # The delivered resolution (and automatic camera) is unknown until
    # capture. This hint is for display only, never for choosing a live map.
    options = prefs.router.settings.desktop
    request = (options.camera, options.resolution, options.framing)
    return calibration_path(prefs.path, screens, request).with_suffix(".last")


def remember_map(prefs, screens, path):
    hint = preview_path(prefs, screens)
    try:
        if not hint.is_file() or hint.read_text() != path.stem:
            write_private(hint, path.stem)
    except (OSError, UnicodeError):
        pass  # A read-only data directory needn't prevent live tracking.


def preview_map(prefs, screens, cameras):
    """Return the saved file and its scores without opening a camera."""
    hint = preview_path(prefs, screens)
    options = prefs.router.settings.desktop
    candidates = []
    if hint.is_file():
        try:
            key = hint.read_text()
            if re.fullmatch("[0-9a-f]{24}", key):
                candidates.append(hint.with_name(key + ".json"))
        except (OSError, UnicodeError):
            pass
    # Maps predating the hint can be identified when the requested camera
    # and capture size match the delivered stream.
    width, height = map(int, options.resolution.split("x"))
    for camera in cameras:
        if options.camera in ("auto", camera["id"], camera["path"]):
            device = (camera["id"], width, height, options.framing)
            candidates.append(calibration_path(prefs.path, screens, device))
    for path in candidates:
        try:
            if model := load_map(path, screens):
                return path, model
        except (OSError, ValueError):
            continue
    return None


def store_map(path, model):
    data = json.dumps({"version": 2, "map": model.dump()}, allow_nan=False)
    write_private(path, data)


def write_private(path, data):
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
