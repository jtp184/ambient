"""Validated preferences shared by replay, calibration and config inspection."""

from dataclasses import dataclass, fields
from difflib import get_close_matches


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
    target: str = "os"


@dataclass(frozen=True)
class Desktop:
    camera: str = "auto"
    microphone: str = "default"
    resolution: str = "1920x1080"
    framing: str = "center"
    frame_rate: int = 20
    dwell_ms: int = 180
    smoothing_ms: int = 80
    show_marker: bool = True
    whistle: bool = False
    cues: bool = False
    confirm_speech: bool = True
    confirm_gesture: bool = False
    allow_typing: bool = False
    allow_close: bool = False
    shortcuts: bool = True
    modifiers: str = "Ctrl+Alt"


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
)
CHOICES = {
    "modifiers": ("Ctrl+Alt", "Super+Alt", "Super+Shift"),
    "resolution": ("640x480", "1280x720", "1920x1080", "2560x1440"),
    "framing": ("wide", "center", "close"),
    "rising": ("arm", "cancel", "ignore"),
    "falling": ("arm", "cancel", "ignore"),
    "voice": ("silent", "verbal"),
    "target": ("os", "agent"),
    "triggers": Controls.triggers,
    "approval_triggers": Controls.triggers,
    "confirm_sources": (*Controls.triggers, "open"),
    "disabled_actions": ACTIONS,
    "confirm_actions": ACTIONS,
}
LIMITS = {
    "frame_rate": (10, 30),
    "dwell_ms": (80, 1500),
    "smoothing_ms": (0, 400),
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
        elif key in ("camera", "microphone"):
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
    desktop: Desktop = Desktop()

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
    for group in fields(Settings):
        yield f"\n[{group.name}]"
        for field in fields(group.type):
            if field.type in (int, float):
                lo, hi = LIMITS.get(field.name, (1, 60000))
                allowed = f"{lo}..{hi}"
            elif field.type is bool:
                allowed = "true or false"
            elif field.name in ("camera", "microphone"):
                allowed = "local device name"
            else:
                allowed = ", ".join(CHOICES[field.name])
            yield f"{field.name} = {json.dumps(field.default)}  # {allowed}"
