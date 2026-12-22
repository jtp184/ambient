"""Resolve shared TOML settings, named profiles and session-only overrides."""

import os
import re
import tomllib
from dataclasses import asdict
from pathlib import Path

import tomlkit

from .core import Router
from .platforms import LinuxPreview
from .settings import Settings, check_keys

STARTER = """# Example angles and connector names. Replace with your own layout.
level = 2
require_window = false
# default_profile = "quiet"

[centers]
left = -25
center = 0
right = 25

[outputs]
left = "DP-1"
center = "DP-2"
right = "HDMI-1"

# Profiles inherit the shared settings above. Lists replace inherited lists.
[profiles.quiet.controls]
triggers = ["hotkey"]
open_listening = false
gestures = false
codes = false

[profiles.quiet.feedback]
voice = "silent"

[profiles.bench]
level = 3
[profiles.bench.controls]
confirm_actions = ["move"]
"""


def user_path():
    home = os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config"
    return Path(home) / "ambient" / "config.toml"


def locate(explicit=None, *, creating=False):
    if explicit:
        return Path(explicit).expanduser()
    if os.getenv("AMBIENT_CONFIG"):
        return Path(os.environ["AMBIENT_CONFIG"]).expanduser()
    path = user_path()
    if not creating and not path.exists() and Path("example.toml").is_file():
        return Path("example.toml")
    return path


def merge(base, patch):
    result = base.copy()
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            result[key] = merge(base[key], value)
        else:
            result[key] = value
    return result


def validate(data):
    options = data.copy()
    outputs = options.pop("outputs", None)
    if "centers" not in options:
        raise ValueError("Missing [centers] table")
    base = {
        k: options.pop(k)
        for k in ("centers", "level", "require_window")
        if k in options
    }
    router = Router(**base, settings=Settings.read(options))
    centers = router.centers
    if outputs is None:
        outputs = {name: name for name in centers}
    if (
        not isinstance(outputs, dict)
        or outputs.keys() != centers.keys()
        or not all(isinstance(v, str) for v in outputs.values())
        or len(set(outputs.values())) != len(centers)
    ):
        raise ValueError("Map each calibrated center to one distinct output")
    LinuxPreview(outputs)
    return router, outputs


class Config:
    def __init__(self, text):
        self.base = tomllib.loads(text)
        self.default = self.base.pop("default_profile", "base")
        self.profiles = self.base.pop("profiles", {})
        if not isinstance(self.profiles, dict):
            raise ValueError("Expected [profiles] table")
        validate(self.base)
        for name, patch in self.profiles.items():
            if not re.fullmatch("[a-zA-Z0-9_-]+", name) or name == "base":
                raise ValueError(f"Invalid or reserved profile name {name!r}")
            try:
                check_keys(
                    patch,
                    (
                        "level",
                        "require_window",
                        "gaze",
                        "feedback",
                        "timing",
                        "controls",
                    ),
                )
                validate(merge(self.base, patch))
            except ValueError as exc:
                raise ValueError(f"profiles.{name}: {exc}") from exc
        self.select(self.default)

    def select(self, profile=None, overrides=()):
        name = self.default if profile is None else profile
        if not isinstance(name, str) or (name != "base" and name not in self.profiles):
            raise ValueError(
                f"Unknown profile {name!r}. Choose from base, "
                + ", ".join(self.profiles)
            )
        data = merge(self.base, self.profiles.get(name, {}))
        for raw in overrides:
            key, sep, value = raw.partition("=")
            if not sep or not re.fullmatch(r"[A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+)*", key):
                raise ValueError("Expected --set section.key=TOML_VALUE")
            data = merge(data, tomllib.loads(raw))
        return validate(data)

    def render(self, profile=None, overrides=()):
        r, outputs = self.select(profile, overrides)
        return tomlkit.dumps(
            dict(
                level=r.level,
                require_window=r.require_window,
                centers=r.centers,
                outputs=outputs,
                **asdict(r.settings),
            )
        )
