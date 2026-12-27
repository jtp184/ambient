"""Derive unambiguous spoken names from the current screen and i3 layout."""

import re
from collections import defaultdict
from unicodedata import category

from ..intent import NUMBERS, display_names, normalize, workspace_id


def positions(screens):
    if len(screens) == 1:
        return ["center"]
    if len(screens) not in (2, 3):
        return [f"screen{i + 1}" for i in range(len(screens))]
    # Use the axis with the larger span. A portrait screen can start well
    # above its landscape neighbor even if both are centered on the desk.
    xs = [s.x + s.width / 2 for s in screens]
    ys = [s.y + s.height / 2 for s in screens]
    vertical = max(ys) - min(ys) > max(xs) - min(xs)
    order = ys if vertical else xs
    if len(set(order)) != len(screens):
        return [f"screen{i + 1}" for i in range(len(screens))]
    names = ["top", "bottom"] if vertical else ["left", "right"]
    if len(screens) == 3:
        names.insert(1, "center")
    return [names[sorted(order).index(coord)] for coord in order]


def location(screen, screens):
    """Give a corner name in a grid or an L-shaped layout."""
    above = any(s.y + s.height <= screen.y for s in screens)
    below = any(s.y >= screen.y + screen.height for s in screens)
    left = any(s.x + s.width <= screen.x for s in screens)
    right = any(s.x >= screen.x + screen.width for s in screens)
    if above != below and left != right:
        return ("bottom" if above else "top") + (" right" if left else " left")
    return ""


def spoken_name(value):
    return normalize(re.sub(r"[\W_]+", " ", value))


def display_aliases(screens, outputs, primary, products=None):
    labels = {name: key for key, name in outputs.items()}
    candidates = defaultdict(set)
    for i, (s, position) in enumerate(zip(screens, positions(screens), strict=True)):
        if s.name not in labels:
            continue
        label = labels[s.name]
        ordinal = NUMBERS[i] if i < len(NUMBERS) else str(i + 1)
        names = [label, position, f"screen {ordinal}", f"display {ordinal}"]
        for part in (products or {}).get(s.name, ()):
            name = spoken_name(part)
            if name and name != "unknown" and not name.isdecimal():
                names.append(name)
        if corner := location(s, screens):
            names.extend([corner, f"{corner} screen"])
        if position in ("left", "right", "top", "bottom", "center"):
            names.extend(
                f"{position} {kind}" for kind in ("screen", "display", "monitor")
            )
        if s.name == primary or len(screens) == 1:
            names.extend(["main", "main screen", "primary display"])
        if s.name.lower().startswith(("edp", "lvds")):
            names.extend(["laptop", "laptop screen"])
        if s.width < s.height:
            names.append("portrait")
        if s.width > 2 * s.height:
            names.append("ultrawide")
        for name in names:
            if name.isprintable() and normalize(name):
                candidates[normalize(name)].add(label)
    return {
        name: next(iter(choices))
        for name, choices in candidates.items()
        if len(choices) == 1
    }


def workspace_rows(workspaces):
    """Retain the numbered defaults and add readable names without guessing ties."""
    rows = {
        str(i): {"id": str(i), "name": str(i), "alias": ""}
        for i in range(1, len(NUMBERS) + 1)
    }
    seen = defaultdict(set)
    numbered = defaultdict(set)
    for item in workspaces:
        if not isinstance(item, dict):
            continue
        name, num = item.get("name"), item.get("num")
        # i3 labels often contain a private-use font icon. Keep the original
        # title for the identity check, but speak only the words beside it.
        if (
            not isinstance(name, str)
            or not name
            or any(not c.isprintable() and category(c) != "Co" for c in name)
        ):
            continue
        if type(num) is int and num >= 0:
            key = str(num)
            numbered[key].add(name)
            title = re.sub(r"^\d+[\s:._-]*", "", name)
        else:
            key = title = name
        if not workspace_id(key):
            continue
        spoken = spoken_name(title).removeprefix("workspace ")
        if spoken in NUMBERS or spoken.isdecimal():
            spoken = ""
        rows[key] = {"id": key, "name": name, "alias": spoken}
        seen[spoken].add(key)
    for row in rows.values():
        if len(numbered[row["id"]]) > 1:
            row["name"] = row["id"]
            row["alias"] = ""
        if len(seen[row["alias"]]) > 1:
            row["alias"] = ""
    for i, word in enumerate(NUMBERS, 1):
        rows[str(i)]["word"] = word
    return list(rows.values())


def detected_commands(aliases, rows):
    commands = {}
    for alias, label in aliases.items():
        commands.update(display_names(alias, label))
    for row in rows:
        key = row["id"]
        action = {"action": "workspace", "argument": key}
        if key.isdecimal():
            commands[f"workspace {key}"] = action
        if row["alias"]:
            commands["workspace " + row["alias"]] = dict(
                action, workspaceName=row["name"]
            )
    return commands
