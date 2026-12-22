import re


def parse(text, *, words=True):
    if not text.isprintable() or "[" in text or "]" in text:
        return
    if text.lower().startswith("type ") and text[5:].strip():
        return dict(action="type", text=text[5:])
    s = normalize(text)
    if words and s.startswith("workspace "):
        numbers = "one two three four five six seven eight nine ten".split()
        if s[10:] in numbers:
            return dict(action="workspace", argument=str(numbers.index(s[10:]) + 1))
    if s in ("play", "pause", "close", "point", "focus"):
        return dict(action=s)
    if s in ("focus here", "focus this window", "focus on this window"):
        return dict(action="focus")
    if s in ("point here", "move pointer here"):
        return dict(action="point")
    m = re.fullmatch(r"(?:scroll|move the page) (up|down)(?: here| a bit)?", s)
    if m:
        return dict(action="scroll", argument=m[1])
    m = re.fullmatch(r"(focus|move this to)(?: the)? (left|right|center)", s)
    if m:
        return dict(action="focus" if m[1] == "focus" else "move", destination=m[2])
    m = re.fullmatch(r"workspace ([1-9]|10)", s)
    if m:
        return dict(action="workspace", argument=m[1])


def normalize(text):
    return " ".join(text.lower().split()).rstrip(".,!?")


class Vocabulary:
    """Exact phrases compiled to existing actions, with no scripts or recursion."""

    def __init__(self, centers, tables):
        from .settings import check_keys

        check_keys(tables, ("outputs", "workspaces", "phrases"), "vocabulary.")
        self.tables = tables
        self.extra = {}
        for group in ("outputs", "workspaces", "phrases"):
            entries = tables.get(group, {})
            if not isinstance(entries, dict):
                raise ValueError(f"vocabulary.{group} must be a table")
            for name, target in entries.items():
                key = normalize(name)
                if not key or not name.isprintable() or "[" in name or "]" in name:
                    raise ValueError(f"Invalid vocabulary name {name!r}")
                if group == "outputs":
                    if not isinstance(target, str) or target not in centers:
                        raise ValueError(f"Unknown output for {name!r}")
                    for verb, action in (("focus", "focus"), ("move this to", "move")):
                        for article in ("", "the "):
                            self.add(
                                f"{verb} {article}{key}",
                                dict(action=action, destination=target),
                            )
                elif group == "workspaces":
                    if type(target) is not int or not 1 <= target <= 10:
                        raise ValueError(
                            f"Expected workspace number 1..10 for {name!r}"
                        )
                    self.add(
                        f"workspace {key}",
                        dict(action="workspace", argument=str(target)),
                    )
                else:
                    command = parse(target) if isinstance(target, str) else None
                    if (
                        not command
                        or command["action"] == "type"
                        or command.get("destination")
                        and command["destination"] not in centers
                    ):
                        raise ValueError(
                            f"Expected a built-in, non-dictation command for {name!r}"
                        )
                    self.add(key, command)

    def add(self, key, command):
        if (
            parse(key)
            or key in self.extra
            or key in ("approve", "deny", "cancel", "confirm", "type")
        ):
            raise ValueError(f"Ambiguous or reserved phrase {key!r}")
        self.extra[key] = command

    def resolve(self, text):
        if not text.isprintable() or "[" in text or "]" in text:
            return
        return parse(text) or self.extra.get(normalize(text))
