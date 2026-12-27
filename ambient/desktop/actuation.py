"""Spatial i3 targets and execution of confirmed, configured desktop actions."""

import json
import os
import re
import subprocess
import sys
import threading
from dataclasses import dataclass, field
from pathlib import Path

from ..effects import EFFECTS, VoiceEffect, launch_args
from ..intent import application_key, workspace_id
from . import destinations, x11


@dataclass(frozen=True)
class Window:
    container: int
    xid: int
    rect: tuple
    # The gaze can shift inside a window between onset and confirmation.
    # Only identity and geometry decide if this is still the same target.
    position: tuple = field(compare=False)
    logical_rect: tuple = field(compare=False)
    application: str = field(default="", compare=False)

    @property
    def criterion(self):
        return f"[con_id={self.container} id={self.xid}]"


def visible_leaves(node):
    if node.get("type") == "con" and node.get("window") is not None:
        yield node
        return
    children = node.get("nodes", [])
    if node.get("layout") in ("tabbed", "stacked"):
        focus = node.get("focus", [])
        children = [c for c in children if focus and c["id"] == focus[0]]
        if len(children) != 1:
            return
    for child in children:
        yield from visible_leaves(child)


def descendants(node):
    yield node
    for child in node.get("nodes", []) + node.get("floating_nodes", []):
        yield from descendants(child)


def rectangle(node):
    return tuple(node["rect"][k] for k in ("x", "y", "width", "height"))


def window_class(leaf):
    info = leaf.get("window_properties")
    return application_key(info.get("class")) if isinstance(info, dict) else ""


def open_applications(excluded):
    return sorted(
        {
            name
            for node in descendants(i3("get_tree"))
            if node.get("window")
            and node["window"] not in excluded
            and (name := window_class(node))
        }
    )


def at_point(tree, point):
    """Return one fully covered leaf, abstaining on edges or overlap.

    Input is an i3 GET_TREE. The visible workspace is first in the local
    content focus stack. Ignore hidden tabs and anything behind a floating
    window intersecting the gaze uncertainty rectangle.
    """
    if not point.ready or tree.get("type") != "root":
        return None
    outputs = [
        node
        for node in tree["nodes"]
        if node.get("type") == "output" and node.get("name") == point.screen.name
    ]
    if len(outputs) != 1:
        return None
    output = outputs[0]
    content = [
        n
        for n in output["nodes"]
        if n.get("type") == "con" and n.get("name") == "content"
    ]
    if len(content) != 1 or not content[0].get("focus"):
        return None
    workspaces = [
        n
        for n in content[0]["nodes"]
        if n.get("type") == "workspace" and n["id"] == content[0]["focus"][0]
    ]
    if len(workspaces) != 1:
        return None
    workspace = workspaces[0]
    # i3 supplies X pixels while Qt uses logical desktop coordinates.
    ox, oy, width, height = rectangle(output)
    sx, sy = width / point.screen.width, height / point.screen.height
    x = ox + (point.x - point.screen.x) * sx
    y = oy + (point.y - point.screen.y) * sy
    rx, ry = point.rx * sx, point.ry * sy

    def intersects(node):
        a, b, w, h = rectangle(node)
        return a < x + rx and b < y + ry and a + w > x - rx and b + h > y - ry

    fullscreen = [
        node
        for node in descendants(workspace)
        if node is not workspace and node.get("fullscreen_mode", 0)
    ]
    floating = [n for n in workspace.get("floating_nodes", []) if intersects(n)]
    layer = fullscreen or floating or [workspace]
    if len(layer) != 1 or (fullscreen and floating and layer[0] not in floating):
        return None
    hits = [n for n in visible_leaves(layer[0]) if intersects(n)]
    if len(hits) != 1:
        return None
    leaf = hits[0]
    a, b, w, h = rectangle(leaf)
    if x - rx < a or y - ry < b or x + rx >= a + w or y + ry >= b + h:
        return None
    if any(
        type(leaf.get(k)) is not int or not 0 < leaf[k] < 2**64
        for k in ("id", "window")
    ):
        return None
    logical = (
        round(point.screen.x + (a - ox) / sx),
        round(point.screen.y + (b - oy) / sy),
        round(w / sx),
        round(h / sy),
    )
    return Window(
        leaf["id"],
        leaf["window"],
        (a, b, w, h),
        (round(x), round(y)),
        logical,
        window_class(leaf),
    )


def invoke(args):
    try:
        return subprocess.run(
            args,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=0.55,
            check=True,
        ).stdout
    except FileNotFoundError as exc:
        raise RuntimeError(f"Install {args[0]} to use this action.") from exc
    except (subprocess.TimeoutExpired, subprocess.CalledProcessError) as exc:
        raise RuntimeError(f"{args[0]} could not complete the request.") from exc


def i3(message_type, command=None):
    args = ["i3-msg", "-t", message_type]
    if socket := os.getenv("I3SOCK"):
        if not Path(socket).is_socket():
            # i3 restarts can leave older shell environments stale.
            path = invoke(["i3", "--get-socketpath"]).strip()
            if not path or not Path(path).is_socket():
                raise RuntimeError("Start i3 to control windows.")
            args.extend(["-s", path])
    if command:
        args.append(command)
    reply = json.loads(invoke(args))
    if command and (not reply or not all(r.get("success") for r in reply)):
        raise RuntimeError("i3 rejected that action. Check the current window.")
    return reply


def current_window(point):
    try:
        return at_point(i3("get_tree"), point)
    except (RuntimeError, OSError, ValueError, TypeError, KeyError):
        return None


def connector(name):
    if not re.fullmatch(r"[A-Za-z0-9_-]+", name):
        raise ValueError("Invalid output name")
    active = [o["name"] for o in i3("get_outputs") if o.get("active")]
    if name not in active:
        raise ValueError("The display layout changed. Reconnect your displays.")
    return name


def bound_action(action):
    return action["action"] in ("type", "close", "move", "scroll", "hotkey") or (
        action["action"] == "focus" and "destination" not in action
    )


def describe(action, point, outputs):
    name = action["action"]
    dest = outputs.get(action.get("destination"), "")
    if name == "focus":
        return f"Focus {dest}" if dest else f"Focus the window on {point.screen.name}"
    if name == "move":
        return f"Move window from {point.screen.name} to {dest}"
    if name == "point":
        x, y = round(point.x - point.screen.x), round(point.y - point.screen.y)
        return f"Move pointer to {point.screen.name} · {x}, {y}"
    if name == "workspace":
        return f"Switch to workspace {action.get('workspaceName', action['argument'])}"
    if name == "scroll":
        return f"Scroll {action['argument']} on {point.screen.name}"
    if name == "type":
        return f"Type {len(action['text'])} characters on {point.screen.name}"
    if name == "close":
        return f"Close the window on {point.screen.name}"
    if name == "hotkey":
        return f"Send {action['label']} to the focused window"
    if name == "launch":
        return f"Launch {action['label']} · “{action['phrase']}”"
    if name in ("python", "shell"):
        return f"Run {action['label']} code for “{action['phrase']}”"
    return f"{name.capitalize()} media"


def start_program(effect):
    """Launch an argv directly, or pass only saved code to the chosen interpreter."""
    source = None
    if effect.kind == "launch":
        args = launch_args(effect.value)
    elif effect.kind in ("shell", "python"):
        args = ["/bin/sh", "-s"] if effect.kind == "shell" else [sys.executable, "-"]
        source = effect.value.encode()
    else:
        raise ValueError("Choose an application or a script.")
    try:
        process = subprocess.Popen(
            args,
            stdin=subprocess.PIPE if source else subprocess.DEVNULL,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        raise ValueError(
            "Could not start the configured program. Check its path."
        ) from exc
    # Feeding a long script or waiting for an application must never block Qt.
    threading.Thread(target=process.communicate, args=(source,), daemon=True).start()


def execute(action, point, window, outputs, warp):
    """Only a confirmed live session can attach the profile's VoiceEffect."""
    name = action["action"]
    if not point.ready or outputs[action["output"]] != point.screen.name:
        raise ValueError("The target is no longer available.")
    if name in EFFECTS:
        effect = action.get("effect")
        if not isinstance(effect, VoiceEffect) or effect.kind != name:
            raise ValueError("Missing configured voice effect.")
        if name == "hotkey":
            if not window or window != current_window(point):
                raise ValueError("Window changed. Look at it and try again.")
            x11.hotkey(window.xid, effect.value)
        else:
            start_program(effect)
    elif name == "point":
        if not point.precise:
            raise ValueError("Calibrate more precisely to move the pointer.")
        warp(round(point.x), round(point.y))
    elif name in ("play", "pause"):
        invoke(["playerctl", name])
    elif name == "workspace":
        number = action["argument"]
        if not workspace_id(number):
            raise ValueError("Unknown workspace")
        if not number.isdecimal() or "workspaceName" in action:
            expected = action.get("workspaceName", number)
            # A new workspace can make a once-unique spoken name ambiguous
            # between arming and confirmation. Reapply the discovery rules.
            rows = destinations.workspace_rows(i3("get_workspaces"))
            if not any(
                row["id"] == number
                and row["name"] == expected
                and ("workspaceName" not in action or row["alias"])
                for row in rows
            ):
                raise ValueError("Workspace changed. Refresh your voice destinations.")
        output = connector(point.screen.name)
        i3("command", f"focus output {output}")
        i3(
            "command",
            f"workspace number {number}"
            if number.isdecimal()
            else f'workspace "{number}"',
        )
    elif name == "focus" and "destination" in action:
        dest = connector(outputs[action["destination"]])
        i3("command", f"focus output {dest}")
    elif bound_action(action):
        if name == "move":
            dest = connector(outputs[action["destination"]])
            if dest == point.screen.name:
                raise ValueError("The window is already on that display.")
        if not window or window != current_window(point):
            raise ValueError("Window changed. Look at it and try again.")
        if name == "move":
            i3("command", f"{window.criterion} move container to output {dest}")
        elif name == "focus":
            i3("command", f"{window.criterion} focus")
        elif name == "close":
            i3("command", f"{window.criterion} kill")
        elif name == "scroll":
            x11.scroll(window.xid, window.position, action["argument"])
        elif name == "type":
            x11.type_text(window.xid, action["text"])
    else:
        raise ValueError("That action is unavailable on this desktop.")
