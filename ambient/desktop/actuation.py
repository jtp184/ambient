"""Spatial i3 targets. Translate only closed, validated desktop actions."""

import json
import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Window:
    container: int
    xid: int
    rect: tuple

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
    return Window(leaf["id"], leaf["window"], (a, b, w, h))


def invoke(args, *, text=None, timeout=0.55):
    try:
        return subprocess.run(
            args,
            input=text,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=timeout,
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
    return action["action"] in ("type", "close", "move", "scroll") or (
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
        return f"Switch to workspace {action['argument']}"
    if name == "scroll":
        return f"Scroll {action['argument']} on {point.screen.name}"
    if name == "type":
        return f"Type {len(action['text'])} characters on {point.screen.name}"
    if name == "close":
        return f"Close the window on {point.screen.name}"
    return f"{name.capitalize()} media"


def execute(action, point, window, outputs, warp):
    """Never execute replay plans, command strings or transcripts as scripts."""
    name = action["action"]
    if not point.ready or outputs[action["output"]] != point.screen.name:
        raise ValueError("The target is no longer available.")
    if name == "point":
        if not point.precise:
            raise ValueError("Calibrate more precisely to move the pointer.")
        warp(round(point.x), round(point.y))
    elif name in ("play", "pause"):
        invoke(["playerctl", name])
    elif name == "workspace":
        number = action["argument"]
        if not re.fullmatch("[1-9]|10", number):
            raise ValueError("Unknown workspace")
        output = connector(point.screen.name)
        i3("command", f"focus output {output}")
        i3("command", f"workspace number {number}")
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
            button = {"up": "4", "down": "5"}[action["argument"]]
            invoke(["xdotool", "click", "--window", str(window.xid), button])
        elif name == "type":
            text = action["text"]
            if not text.isascii() or not text.isprintable() or len(text) > 160:
                raise ValueError("Dictate up to 160 printable English characters.")
            invoke(
                [
                    "xdotool",
                    "type",
                    "--window",
                    str(window.xid),
                    "--delay",
                    "3",
                    "--file",
                    "-",
                ],
                text=text,
                timeout=2,
            )
    else:
        raise ValueError("That action is unavailable on this desktop.")
