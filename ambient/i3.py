"""Reduce an offline i3 GET_TREE snapshot to selected leaf IDs only."""

import json


def selected_leaf(node):
    # Follow the local focus stack even on globally unfocused outputs.
    while True:
        children = []
        for field in ("nodes", "floating_nodes"):
            group = node.get(field, [])
            if not isinstance(group, list) or any(
                not isinstance(c, dict) for c in group
            ):
                raise ValueError("Invalid i3 child list")
            children.extend(group)
        if not children:
            if node.get("type") != "con" or node.get("window") is None:
                return None
            token = node.get("id")
            if type(token) is not int or not 0 < token < 2**64:
                raise ValueError("Invalid i3 container ID")
            return token
        focus = node.get("focus", [])
        if not isinstance(focus, list) or not focus or type(focus[0]) is not int:
            return None
        matches = [c for c in children if c.get("id") == focus[0]]
        if len(matches) != 1:
            return None
        node = matches[0]
        if node.get("type") == "dockarea":
            return None


def snapshot(text, outputs):
    tree = json.loads(text)
    if (
        not isinstance(tree, dict)
        or tree.get("type") != "root"
        or not isinstance(tree.get("nodes"), list)
    ):
        raise ValueError("Expected an i3 root tree")
    found = {}
    for node in tree["nodes"]:
        if not isinstance(node, dict):
            raise ValueError("Invalid i3 output")
        if node.get("type") != "output":
            continue
        name = node.get("name")
        if name not in outputs.values():
            continue
        if name in found:
            raise ValueError("Duplicate i3 output")
        found[name] = selected_leaf(node)
    ids = [v for v in found.values() if v is not None]
    if len(set(ids)) != len(ids):
        raise ValueError("Duplicate selected i3 container")
    return {name: found.get(connector) for name, connector in outputs.items()}
