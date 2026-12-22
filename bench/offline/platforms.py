"""Pure plans for inspection. No shell or input device access."""

import re
from typing import Protocol


class Platform(Protocol):
    def plan(self, intent: dict) -> list[list[str]]: ...


class MacStub:
    def plan(self, intent):
        return []


class LinuxPreview:
    def __init__(self, outputs):
        if not all(re.fullmatch(r"[A-Za-z0-9_-]+", v) for v in outputs.values()):
            raise ValueError("Invalid output name")
        self.outputs = outputs

    def plan(self, intent):
        action = intent["action"]
        if action not in (
            "move",
            "focus",
            "workspace",
            "scroll",
            "play",
            "pause",
            "close",
            "type",
        ):
            return []
        source = self.outputs[intent["output"]]
        if action == "focus":
            return [
                [
                    "i3",
                    "focus",
                    "output",
                    self.outputs[intent["destination"]]
                    if "destination" in intent
                    else source,
                ]
            ]
        steps = [["i3", "focus", "output", source]]
        if "container" in intent:
            steps = [["i3", f"[con_id={intent['container']}]", "focus"]]
        if action == "move":
            steps.append(
                [
                    "i3",
                    "move",
                    "container",
                    "to",
                    "output",
                    self.outputs[intent["destination"]],
                ]
            )
        if action == "workspace":
            steps.append(["i3", "workspace", "number", intent["argument"]])
        if action == "scroll":
            steps.append(
                ["uinput", "REL_WHEEL", "1" if intent["argument"] == "up" else "-1"]
            )
        if action in ("play", "pause"):
            steps.append(["media", action])
        if action == "close":
            steps.append(["i3", "kill"])
        if action == "type":
            steps.append(["text", intent["text"]])
        return steps
