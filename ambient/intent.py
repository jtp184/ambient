"""Exact, editable spoken phrases compiled to configured actions."""

import re

from .effects import EFFECTS, VoiceEffect

NUMBERS = [
    "one",
    "two",
    "three",
    "four",
    "five",
    "six",
    "seven",
    "eight",
    "nine",
    "ten",
]


def normalize(text):
    return " ".join(text.lower().split()).rstrip(".,!?")


def application_key(name):
    """An i3 window class, never a title or window contents."""
    if not isinstance(name, str) or not name.isprintable() or len(name) > 128:
        return ""
    return name.strip().casefold()


def workspace_id(value):
    """Only these identifiers may be used in an i3 workspace command."""
    return isinstance(value, str) and bool(
        re.fullmatch(r"[0-9]{1,5}|[^\W\d][\w .:+-]{0,95}", value)
    )


def defaults():
    yield "point here", {"action": "point"}
    yield "focus here", {"action": "focus"}
    for action in ("pause", "play", "point", "focus", "close"):
        yield action, {"action": action}
    yield "move pointer here", {"action": "point"}
    for phrase in ("focus this window", "focus on this window"):
        yield phrase, {"action": "focus"}
    for direction in ("up", "down"):
        for verb in ("scroll", "move the page"):
            for suffix in ("", " here", " a bit"):
                yield (
                    f"{verb} {direction}{suffix}",
                    {"action": "scroll", "argument": direction},
                )
    for number, word in enumerate(NUMBERS, 1):
        for label in (word, str(number)):
            yield f"workspace {label}", {"action": "workspace", "argument": str(number)}
    for name in ("left", "right", "center"):
        yield from display_names(name, name)


def display_names(key, target):
    for verb, action in (("focus", "focus"), ("move this to", "move")):
        for article in ("", "the "):
            yield f"{verb} {article}{key}", {"action": action, "destination": target}


DEFAULTS = dict(defaults())


def parse(text, *, words=True):
    if not text.isprintable() or "[" in text or "]" in text:
        return
    if text.lower().startswith("type ") and text[5:].strip():
        return {"action": "type", "text": text[5:]}
    key = normalize(text)
    if not words and key.startswith("workspace ") and key[10:] in NUMBERS:
        return
    if key in DEFAULTS:
        return DEFAULTS[key].copy()


def phrase_key(text):
    if not text.isprintable() or "[" in text or "]" in text:
        return ""
    if text.lower().startswith("type ") and text[5:].strip():
        return "type"
    return normalize(text)


def target_name(command):
    action = command["action"]
    if "destination" in command:
        return ("focus " if action == "focus" else "move this to ") + command[
            "destination"
        ]
    if "argument" in command:
        return f"{action} {command['argument']}"
    return action


def vocabulary_table(tables, name, path="vocabulary."):
    entries = tables.get(name, {})
    if not isinstance(entries, dict):
        raise ValueError(f"{path}{name} must be a table")
    return entries


class Vocabulary:
    """Profiles inherit individual bindings, switches and feedback independently."""

    def __init__(self, centers, tables, *, detected=None):
        from .settings import check_keys

        groups = ("outputs", "workspaces", "phrases", "actions", "enabled", "responses")
        check_keys(tables, (*groups, "applications"), "vocabulary.")
        self.tables = tables
        self.effects = {}
        self.detected = set()
        self.commands = {
            k: v
            for k, v in DEFAULTS.items()
            if v.get("destination") is None or v["destination"] in centers
        }
        self.commands["type"] = {"action": "type"}
        self.targets = {target_name(c): c for c in self.commands.values()}
        for name in centers:
            for action in ("focus", "move"):
                command = {"action": action, "destination": name}
                self.targets[target_name(command)] = command
        self.targets["reply"] = {"action": "reply"}
        self.enabled = {}
        self.responses = {}
        self.custom = {}
        for group in groups:
            if group == "actions" and detected:
                # Configured phrases and aliases always win over discovery.
                for phrase, command in detected.items():
                    if phrase not in self.commands:
                        self.commands[phrase] = command
                        self.detected.add(phrase)
            entries = vocabulary_table(tables, group)
            for name, target in entries.items():
                key = normalize(name)
                if not key or not name.isprintable() or "[" in name or "]" in name:
                    raise ValueError(f"Invalid vocabulary name {name!r}")
                if group == "outputs":
                    if not isinstance(target, str) or target not in centers:
                        raise ValueError(f"Unknown output for {name!r}")
                    for phrase, command in display_names(key, target):
                        self.add(phrase, command)
                        self.targets[target_name(command)] = command
                elif group == "workspaces":
                    if type(target) not in (int, str) or not workspace_id(str(target)):
                        raise ValueError(
                            f"Expected a workspace name or number for {name!r}"
                        )
                    self.add(
                        f"workspace {key}",
                        {"action": "workspace", "argument": str(target)},
                    )
                elif group == "enabled":
                    if type(target) is not bool or name != key:
                        raise ValueError("Use a normalized phrase and true or false.")
                    self.enabled[key] = target
                elif group == "responses":
                    if (
                        name != key
                        or not isinstance(target, str)
                        or len(target) > 240
                        or not target.isprintable()
                        or (target and not any(c.isalnum() for c in target))
                    ):
                        raise ValueError(
                            "Use up to 240 printable characters for the response."
                        )
                    self.responses[key] = target
                else:
                    if isinstance(target, list) and len(target) == 2:
                        effect = VoiceEffect(*target)
                        self.effects[key] = effect
                        command = effect.command(key)
                    elif isinstance(target, str):
                        self.effects.pop(key, None)
                        command = self.targets.get(target) or parse(target)
                        if (
                            not command
                            and target.startswith("workspace ")
                            and workspace_id(target[10:])
                        ):
                            command = {"action": "workspace", "argument": target[10:]}
                    else:
                        raise ValueError("Choose a command for this phrase.")
                    if (
                        not command
                        or (
                            command["action"] == "type"
                            and not (group == "actions" and key == target == "type")
                        )
                        or command.get("destination") not in (None, *centers)
                    ):
                        raise ValueError(
                            f"Expected a built-in, non-dictation command for {name!r}"
                        )
                    if group == "actions":
                        if name != key or key == "type" and target != "type":
                            raise ValueError(
                                "Use a normalized phrase. Type is reserved for dictation."
                            )
                        # A deleted base phrase cannot be revived by a profile override.
                        if key in self.commands:
                            self.commands[key] = command
                    else:
                        self.add(key, command)
                        self.custom[key] = name
        for key, cmd in self.commands.items():
            if cmd["action"] == "reply" and not self.responses.get(key):
                raise ValueError(f"Enter a response for “{key}”.")

        # A local vocabulary changes words only. Capture, permissions, and
        # confirmation requirements always come from the selected profile.
        self.applications = {}
        apps = vocabulary_table(tables, "applications")
        for app, patch in apps.items():
            if not app or application_key(app) != app:
                raise ValueError("Use a lowercase application class.")
            path = f"vocabulary.applications.{app}."
            check_keys(patch, ("phrases", "enabled", "actions", "responses"), path)
            merged = {key: dict(tables.get(key, {})) for key in groups}
            for key in patch:
                merged[key].update(vocabulary_table(patch, key, path))
            if any(patch.values()):
                self.applications[app] = Vocabulary(centers, merged, detected=detected)

    def for_app(self, name):
        return self.applications.get(application_key(name), self)

    def add(self, key, command):
        if (
            parse(key)
            or key in self.commands
            or key in ("approve", "deny", "cancel", "confirm", "type")
        ):
            raise ValueError(f"Ambiguous or reserved phrase {key!r}")
        self.commands[key] = command

    def entries(self, explicit=None):
        explicit = explicit or {}
        additions = explicit.get("phrases", {})
        overrides = set().union(
            *(explicit.get(group, {}) for group in ("actions", "enabled", "responses"))
        )
        return [
            {
                "phrase": key,
                "removable": self.custom[key]
                if self.custom.get(key) in additions
                else "",
                "changed": key in overrides,
                "custom": key in self.custom,
                "detected": key in self.detected,
                "target": target_name(command),
                "action": command["action"],
                "value": self.effects[key].value
                if command["action"] in EFFECTS
                else "",
                "response": self.responses.get(key, ""),
                "enabled": self.enabled.get(key, True),
            }
            for key, command in self.commands.items()
        ]

    def resolve(self, text):
        key = phrase_key(text)
        if not key or not self.enabled.get(key, True):
            return
        if key == "type":
            return parse(text)
        if key in self.commands:
            return self.commands[key].copy()
