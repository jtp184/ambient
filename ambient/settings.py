"""Validated preferences shared by replay, calibration and config inspection."""

import dataclasses
from dataclasses import dataclass, fields
from difflib import get_close_matches
from pathlib import Path

from .effects import EFFECTS, SENSITIVE
from .feedback import EVENTS, SOUNDS, STYLES
from .gestures import (
    DEFAULT_BINDINGS,
    HAND_ACTIONS,
    LEGACY_POSES,
    MATCH,
    POSES,
    SIZE,
    difference,
)
from .melody import BEND_ACTIONS, COMMANDS, check_patterns


def check_keys(data, allowed, path=""):
    if not isinstance(data, dict):
        raise ValueError(f"{path} must be a TOML table")
    for key in data:
        if key not in allowed:
            match = get_close_matches(key, allowed, n=1)
            hint = f" (did you mean {match[0]}?)" if match else ""
            raise ValueError(f"Unknown setting {path}{key}{hint}")


@dataclass(frozen=True)
class Gaze:
    samples: int = 3
    gap_ms: int = 200
    stale_ms: int = 300
    radius_deg: float = 15
    margin_deg: float = 3


@dataclass(frozen=True)
class Timing:
    arm_ms: int = 2000
    speech_ms: int = 5000
    command_pause_ms: int = 320
    confirm_ms: int = 3000
    approval_ms: int = 10000
    quiet_ms: int = 1500


@dataclass(frozen=True)
class Controls:
    triggers: tuple = ("hotkey", "wake", "whistle")
    confirm_sources: tuple = ()
    approval_triggers: tuple = ("hotkey", "wake", "whistle")
    rising: str = "arm"
    falling: str = "cancel"
    open_listening: bool = True
    gestures: bool = True
    hand_samples: int = 3
    release_samples: int = 2
    hand_gap_ms: int = 200
    codes: bool = True
    disabled_actions: tuple = ()
    confirm_actions: tuple = ()


@dataclass(frozen=True)
class Feedback:
    voice: str = "silent"
    calibration_audio: bool = True
    target: str = "os"
    engine: str = "system"
    speaker: int = 21
    speed: int = 100
    volume: int = 65


@dataclass(frozen=True)
class Cues:
    volume: int = 100
    style: str = "classic"
    sounds: dict = dataclasses.field(default_factory=dict)
    enabled: dict = dataclasses.field(default_factory=dict)

    def __post_init__(self):
        check_keys(self.sounds, EVENTS, "cues.sounds.")
        check_keys(self.enabled, EVENTS, "cues.enabled.")
        for sound in self.sounds.values():
            if not isinstance(sound, str) or not (
                sound in SOUNDS
                or (
                    len(sound) <= 4096
                    and sound.isprintable()
                    and Path(sound).is_absolute()
                    and Path(sound).suffix.lower() == ".wav"
                )
            ):
                raise ValueError("Choose a built-in sound or a local WAV file.")
        if any(type(value) is not bool for value in self.enabled.values()):
            raise ValueError("cues.enabled expects true or false for each event.")

    def sound(self, event):
        return self.sounds.get(event, EVENTS[event][1])

    def active(self, event):
        return self.enabled.get(event, EVENTS[event][2])


@dataclass(frozen=True)
class Desktop:
    camera: str = "auto"
    microphone: str = "default"
    resolution: str = "1920x1080"
    framing: str = "center"
    frame_rate: int = 20
    dwell_ms: int = 180
    smoothing_ms: int = 140
    show_marker: bool = True
    whistle: bool = False
    cues: bool = False
    confirm_speech: bool = True
    confirm_whistle: bool = True
    confirm_gesture: bool = False  # Read old profiles without reassigning thumbs up.
    allow_typing: bool = False
    allow_close: bool = False
    allow_whistle_confirmation: bool = False
    allow_gesture_confirmation: bool = False
    shortcuts: bool = True
    modifiers: str = "Ctrl+Alt"

    def can_confirm(self, action, source):
        if action not in SENSITIVE:
            return True
        if source == "whistle":
            return self.allow_whistle_confirmation
        if source == "gesture":
            return self.allow_gesture_confirmation
        return False


@dataclass(frozen=True)
class Appearance:
    dock_position: str = "top-right"
    dock_screen: str = "auto"
    dock_x: int = 0
    dock_y: int = 0
    compact_icons: bool = False
    hide_on_control: bool = False
    close_to_dock: bool = False
    marker_on_demand: bool = False
    quiet_background: bool = False


@dataclass(frozen=True)
class Hands:
    hold_ms: int = 600
    bindings: dict = dataclasses.field(default_factory=dict)
    poses: dict = dataclasses.field(default_factory=dict)
    sides: dict = dataclasses.field(default_factory=dict)
    enabled: dict = dataclasses.field(default_factory=dict)

    def side(self, name):
        if len(self.poses.get(name, [])) == 2 * SIZE:
            return "both"
        return self.sides.get(name, "either")

    def __post_init__(self):
        names = (*POSES, *self.poses)
        check_keys(self.sides, names, "hands.sides.")
        check_keys(self.enabled, names, "hands.enabled.")
        if any(type(value) is not bool for value in self.enabled.values()):
            raise ValueError("hands.enabled expects true or false for each pose.")
        seen = []
        used = {s.casefold() for s in (*POSES, *POSES.values(), "Unknown", "None")}
        for name, shape in self.poses.items():
            if (
                not name
                or not name.isprintable()
                or len(name) > 40
                or name != name.strip()
                or (name not in POSES and name.casefold() in used)
                or not isinstance(shape, list)
                or len(shape) not in (SIZE, 2 * SIZE)
                or any(type(x) not in (float, int) or not 0 <= x <= 5 for x in shape)
            ):
                raise ValueError(
                    "Choose a distinct gesture name and capture a complete hand pose."
                )
            side = self.side(name)
            if any(
                (side == other or "either" in (side, other))
                and difference(shape, previous) < MATCH * 1.5
                for other, previous in seen
            ):
                raise ValueError(
                    "This pose is too similar to another gesture. Try a different shape."
                )
            used.add(name.casefold())
            seen.append((side, shape))
        for name, side in self.sides.items():
            if side not in (
                ("both",)
                if len(self.poses.get(name, [])) == 2 * SIZE
                else ("left", "right", "either")
            ):
                raise ValueError("Choose the hand or hands used to capture this pose.")
        check_keys(
            self.bindings, (*POSES, *LEGACY_POSES, *self.poses), "hands.bindings."
        )
        if any(action not in HAND_ACTIONS for action in self.bindings.values()):
            raise ValueError("Choose an available gesture action.")

    def binding(self, name):
        return self.bindings.get(name, DEFAULT_BINDINGS.get(name, "ignore"))

    def actions(self):
        return {
            name: self.binding(name) if self.enabled.get(name, True) else "ignore"
            for name in (*POSES, *self.poses)
        }


@dataclass(frozen=True)
class Whistle:
    mode: str = "glides"
    arch: str = "arm"
    dip: str = "cancel"
    low_hz: int = 1000
    high_hz: int = 4000
    pause_ms: int = 384
    quick_notes: bool = False
    guidance: bool = True
    patterns: dict = dataclasses.field(default_factory=dict)

    def __post_init__(self):
        if self.high_hz - self.low_hz < 500:
            raise ValueError(
                "Leave at least 500 Hz between whistle.low_hz and whistle.high_hz."
            )

    def meaning(self, pattern, controls):
        if pattern in ("arch", "dip"):
            if self.mode != "bends":
                return "ignore"
            return self.arch if pattern == "arch" else self.dip
        if pattern in ("rise", "fall"):
            if self.mode not in ("glides", "both"):
                return "ignore"
            return controls.rising if pattern == "rise" else controls.falling
        if pattern and self.mode != "glides":
            for action, tune in self.patterns.items():
                if tune == pattern:
                    return action
        return "ignore"


ACTIONS = (
    "move",
    "focus",
    "point",
    "type",
    "close",
    "scroll",
    "pause",
    "play",
    "workspace",
    *EFFECTS,
)
CHOICES = {
    "style": STYLES,
    "dock_position": (
        "free",
        "top-left",
        "top",
        "top-right",
        "bottom-left",
        "bottom",
        "bottom-right",
    ),
    "mode": ("glides", "both", "melodies", "bends"),
    "arch": BEND_ACTIONS,
    "dip": BEND_ACTIONS,
    "modifiers": ("Ctrl+Alt", "Super+Alt", "Super+Shift"),
    "resolution": ("640x480", "1280x720", "1920x1080", "2560x1440"),
    "framing": ("wide", "center", "close"),
    "rising": BEND_ACTIONS,
    "falling": BEND_ACTIONS,
    "voice": ("silent", "verbal"),
    "engine": ("system", "neural"),
    "target": ("os", "agent"),
    "triggers": Controls.triggers,
    "approval_triggers": Controls.triggers,
    "confirm_sources": (*Controls.triggers, "open"),
    "disabled_actions": ACTIONS,
    "confirm_actions": ACTIONS,
}
LIMITS = {
    "dock_x": (0, 100000),
    "dock_y": (0, 100000),
    "command_pause_ms": (160, 960),
    "speaker": (0, 903),
    "speed": (75, 150),
    "volume": (1, 100),
    "low_hz": (500, 4500),
    "high_hz": (1000, 5000),
    "pause_ms": (256, 800),
    "frame_rate": (10, 30),
    "dwell_ms": (80, 1500),
    "smoothing_ms": (0, 400),
    "hold_ms": (300, 1500),
    "hand_samples": (2, 30),
    "release_samples": (2, 30),
    "hand_gap_ms": (1, 1000),
    "samples": (1, 60),
    "gap_ms": (1, 5000),
    "stale_ms": (1, 10000),
    "radius_deg": (0.1, 180),
    "margin_deg": (0.1, 180),
    "quiet_ms": (0, 10000),
}


def section(cls, values, path):
    schema = {f.name: f.type for f in fields(cls)}
    check_keys(values, schema, path)
    result = {}
    for key, value in values.items():
        kind = schema[key]
        if kind in (int, float):
            low, high = LIMITS.get(key, (1, 60000))
            if (
                type(value) not in ((int, float) if kind is float else (int,))
                or not low <= value <= high
            ):
                raise ValueError(
                    f"{path}{key} expects {kind.__name__} in {low}..{high}"
                )
        elif kind is dict:
            if not isinstance(value, dict):
                raise ValueError(f"{path}{key} must be a table")
            if key == "patterns":
                check_keys(value, COMMANDS, path + key + ".")
                value = check_patterns(value)
        elif kind is tuple:
            if (
                not isinstance(value, list)
                or any(item not in CHOICES[key] for item in value)
                or len(value) != len(set(value))
            ):
                raise ValueError(
                    f"{path}{key} expects unique entries from {CHOICES[key]}"
                )
            value = tuple(value)
        elif key in ("camera", "microphone", "dock_screen"):
            if (
                not isinstance(value, str)
                or not value.strip()
                or not value.isprintable()
                or len(value) > 512
            ):
                raise ValueError(f"{path}{key} expects a device name")
        elif kind is str and value not in CHOICES[key]:
            raise ValueError(f"{path}{key} expects one of {CHOICES[key]}")
        elif type(value) is not kind:
            raise ValueError(f"{path}{key} expects {kind.__name__}")
        result[key] = value
    return cls(**result)


@dataclass(frozen=True)
class Settings:
    gaze: Gaze = Gaze()
    timing: Timing = Timing()
    controls: Controls = Controls()
    feedback: Feedback = Feedback()
    cues: Cues = Cues()
    desktop: Desktop = Desktop()
    appearance: Appearance = Appearance()
    hands: Hands = Hands()
    whistle: Whistle = Whistle()

    @classmethod
    def read(cls, data):
        sections = {f.name: f.type for f in fields(cls)}
        check_keys(data, sections)
        return cls(**{k: section(sections[k], v, k + ".") for k, v in data.items()})


def reference():
    """Build a compact settings reference from the runtime validation rules."""
    import json

    yield "level = 2  # 0..4"
    yield "require_window = false  # true or false"
    yield "\n[vocabulary.phrases]"
    yield '# "take five" = "pause"'
    yield '# "save this" = ["hotkey", "Ctrl+S"]'
    yield '# "open browser" = ["launch", "firefox"]'
    yield "\n[vocabulary.enabled]"
    yield '# "focus here" = false'
    yield "\n[vocabulary.actions]"
    yield '# "point here" = "focus"'
    yield "\n[vocabulary.responses]"
    yield '# "pause" = "Enjoy your break."'
    yield "# [vocabulary.applications.firefox.enabled]"
    yield '# "pause" = false'
    for group in fields(Settings):
        yield f"\n[{group.name}]"
        for field in fields(group.type):
            if field.name == "confirm_gesture":
                continue
            if field.type in (int, float):
                lo, hi = LIMITS.get(field.name, (1, 60000))
                allowed = f"{lo}..{hi}"
            elif field.type is dict:
                if group.name == "cues":
                    yield f"\n[cues.{field.name}]"
                    if field.name == "sounds":
                        yield "# " + ", ".join(SOUNDS) + " or an absolute PCM WAV path"
                    for key, (_, sound, enabled) in EVENTS.items():
                        default = sound if field.name == "sounds" else enabled
                        yield f"# {key} = {json.dumps(default)}"
                    continue
                if group.name == "hands":
                    yield f"\n[hands.{field.name}]"
                    if field.name == "bindings":
                        yield '# Open_Palm = "cancel"'
                        yield '# Closed_Fist = "point"'
                    continue
                yield "\n[whistle.patterns]"
                yield "# Actions include " + ", ".join(COMMANDS)
                yield '# point = "up-down"  # 2–6 steps of up, down or same'
                continue
            elif field.type is bool:
                allowed = "true or false"
            elif field.name in ("camera", "microphone", "dock_screen"):
                allowed = "local device name"
            else:
                allowed = ", ".join(CHOICES[field.name])
            yield f"{field.name} = {json.dumps(field.default)}  # {allowed}"
