"""Validate literal, locally configured voice effects without opening a display."""

import shlex
from dataclasses import dataclass
from functools import cache
from pathlib import Path

EFFECTS = ("hotkey", "launch", "shell", "python")
SENSITIVE = frozenset(("type", "close", *EFFECTS))


@cache
def key_names():
    from Xlib import XK

    XK.load_keysym_group("xf86")
    XK.load_keysym_group("xkb")
    names = {
        name[3:].casefold().replace("_", ""): value
        for name, value in vars(XK).items()
        if name.startswith("XK_")
    }
    for alias, key in {
        "ctrl": "controll",
        "control": "controll",
        "shift": "shiftl",
        "alt": "altl",
        "altgr": "isolevel3shift",
        "super": "superl",
        "meta": "superl",
        "win": "superl",
        "enter": "return",
        "backtab": "isolefttab",
        "esc": "escape",
        "del": "delete",
        "ins": "insert",
        "pgup": "prior",
        "pgdown": "next",
        "pgdn": "next",
        "spacebar": "space",
        "volumeup": "xf86audioraisevolume",
        "volumedown": "xf86audiolowervolume",
        "volumemute": "xf86audiomute",
        "medianext": "xf86audionext",
        "mediaprevious": "xf86audioprev",
        "mediaplay": "xf86audioplay",
        "togglemediaplay/pause": "xf86audioplay",
        "mediapause": "xf86audiopause",
        "mediastop": "xf86audiostop",
        "monitorbrightnessup": "xf86monbrightnessup",
        "monitorbrightnessdown": "xf86monbrightnessdown",
    }.items():
        names[alias] = names[key]
    return names


def key_symbols(chord):
    """Accept single keys, X11 names and simultaneous chords, including Ctrl++."""
    names = key_names()
    tokens = chord.split("+")
    if chord == "+" or chord.endswith("++"):
        tokens[-2:] = ["plus"]
    if len(tokens) >= 2 and tokens[-2].strip().lower() == "num":
        # Qt PortableText calls keypad keys Num+1, Num++ and so on.
        key = tokens[-1].strip().lower()
        suffix = {
            "plus": "add",
            "-": "subtract",
            "*": "multiply",
            "/": "divide",
            ".": "decimal",
            ",": "separator",
            "=": "equal",
            "del": "delete",
            "ins": "insert",
            "pgup": "prior",
            "pgdown": "next",
        }.get(key, key)
        tokens[-2:] = ["kp" + suffix]
    result = []
    for token in tokens:
        key = token.strip().lower()
        # X11 uses the Latin-1 code point directly for printable characters.
        if len(key) == 1 and ord(key) <= 255 and key.isprintable():
            symbol = ord(key)
        else:
            compact = key.replace("_", "").replace(" ", "")
            symbol = names.get(compact) or names.get("xf86" + compact)
        if not symbol or symbol in result:
            raise ValueError("Use distinct key names, for example Ctrl+Shift+S or F5.")
        result.append(symbol)
    return result


def launch_args(value):
    try:
        args = shlex.split(value)
    except ValueError as exc:
        raise ValueError(
            "Check the quotes around the application and arguments."
        ) from exc
    if not args or not args[0] or args[0].startswith("-"):
        raise ValueError("Enter an application executable or choose an installed app.")
    return args


@dataclass(frozen=True)
class VoiceEffect:
    kind: str
    value: str

    def __post_init__(self):
        if (
            self.kind not in EFFECTS
            or not isinstance(self.value, str)
            or not self.value.strip()
            or "\0" in self.value
            or len(self.value) > 16384
        ):
            raise ValueError("Choose an effect and enter up to 16,384 characters.")
        if self.kind in ("hotkey", "launch") and not self.value.isprintable():
            raise ValueError("Enter a single line for this action.")
        if self.kind == "hotkey":
            key_symbols(self.value)
        if self.kind == "launch":
            launch_args(self.value)

    def command(self, key):
        # Raw code and command arguments stay out of the router, prompts and
        # replay output. Look up this exact binding again at execution time.
        label = {
            "hotkey": self.value,
            "shell": "shell",
            "python": "Python",
        }.get(self.kind)
        if self.kind == "launch":
            argv = launch_args(self.value)
            if argv[0] == "gtk-launch" and len(argv) == 2:
                label = argv[1]
            elif argv[:2] == ["gio", "launch"] and len(argv) == 3:
                label = Path(argv[2]).name
            else:
                label = argv[0]
        return {"action": self.kind, "phrase": key, "label": label}
