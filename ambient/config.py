"""Resolve shared TOML settings, named profiles and session-only overrides."""

import os
import re
import tomllib
from dataclasses import asdict
from difflib import unified_diff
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

# Optional speech shortcuts. Use any exact phrase with a built-in action.
# [vocabulary.outputs]
# main = "center"
# [vocabulary.workspaces]
# research = 3
# [vocabulary.phrases]
# "take a break" = "pause"

# Profiles inherit the shared settings above. Lists replace inherited lists.
[profiles.quiet.controls]
triggers = ["hotkey"]
open_listening = false
gestures = false
codes = false

[profiles.quiet.feedback]
voice = "silent"

[profiles.cautious.controls]
confirm_sources = ["wake", "open"]
approval_triggers = ["hotkey"]
gestures = false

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
        for k in ("centers", "level", "require_window", "vocabulary")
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
                        "vocabulary",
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
            parts, value = assignment(raw)
            for part in reversed(parts):
                value = {part: value}
            data = merge(data, value)
        return validate(data)

    def diff(self, profile=None, overrides=()):
        # Compare with the inherited base. For a base edit show just the overrides.
        before = self.render("base").splitlines(keepends=True)
        after = self.render(profile, overrides).splitlines(keepends=True)
        return "".join(
            unified_diff(
                before, after, "base", f"{profile or self.default} (effective)", n=1
            )
        )

    def render(self, profile=None, overrides=()):
        r, outputs = self.select(profile, overrides)
        return tomlkit.dumps(
            dict(
                level=r.level,
                require_window=r.require_window,
                centers=r.centers,
                outputs=outputs,
                vocabulary=r.vocabulary.tables,
                **asdict(r.settings),
            )
        )


def key_parts(key):
    parts, value = assignment(key + "=true")
    if value is not True:
        raise ValueError("Expected a setting name for --unset")
    return parts


def assignment(raw):
    if "\n" in raw or "\r" in raw:
        raise ValueError("Expected one KEY=TOML_VALUE")
    # Let the same parser handle quoted dotted keys in files and CLI edits.
    value = tomllib.loads(raw)
    parts = []
    while isinstance(value, dict):
        if len(value) != 1:
            raise ValueError("Expected one KEY=TOML_VALUE")
        key, value = next(iter(value.items()))
        parts.append(key)
    return parts, value


def change(text, profile, assignments, removals):
    if not assignments and not removals:
        raise ValueError("Provide at least one --set or --unset")
    config = Config(text)
    document = tomlkit.parse(text)
    root = document
    if profile and profile != "base":
        config.select(profile)
        root = document["profiles"][profile]
    edits = [assignment(raw) for raw in assignments] + [
        (key_parts(key), None) for key in removals
    ]
    if len({tuple(parts) for parts, _ in edits}) != len(edits):
        raise ValueError("Specify each setting only once per save")
    for parts, value in edits:
        table = root
        if parts[0] == "profiles":
            raise ValueError("Choose a profile with --profile")
        for key in parts[:-1]:
            if key not in table and value is not None:
                table[key] = tomlkit.table()
            if not isinstance(table.get(key), dict):
                raise ValueError(f"Missing or invalid table {key}")
            table = table[key]
        key = parts[-1]
        if isinstance(table.get(key), dict) or isinstance(value, dict):
            raise ValueError("Edit individual settings, not entire tables")
        if value is None:
            if key not in table:
                raise ValueError(f"No explicit setting {'.'.join(parts)}")
            del table[key]
        else:
            table[key] = value
    proposed = tomlkit.dumps(document)
    Config(proposed)
    return proposed


def save(path, text, profile, assignments, removals):
    import tempfile

    proposed = change(text, profile, assignments, removals)
    target = path.resolve(strict=True)
    with tempfile.NamedTemporaryFile(
        dir=target.parent, delete=False, mode="w", encoding="utf-8"
    ) as stream:
        temporary = Path(stream.name)
    try:
        temporary.write_text(proposed, encoding="utf-8")
        if target.read_text(encoding="utf-8") != text:
            raise ValueError("Configuration changed during edit. Retry the command.")
        temporary.replace(target)
    finally:
        temporary.unlink(missing_ok=True)
