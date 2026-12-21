import re


def parse(text, *, words=True):
    if not text.isprintable() or "[" in text or "]" in text:
        return
    if text.lower().startswith("type ") and text[5:].strip():
        return dict(action="type", text=text[5:])
    s = " ".join(text.lower().split()).rstrip(".,!?")
    if words and s.startswith("workspace "):
        numbers = "one two three four five six seven eight nine ten".split()
        if s[10:] in numbers:
            return dict(action="workspace", argument=str(numbers.index(s[10:]) + 1))
    if s in ("play", "pause", "close"):
        return dict(action=s)
    m = re.fullmatch(r"(focus|move this to)(?: the)? (left|right|center)", s)
    if m:
        return dict(action="focus" if m[1] == "focus" else "move", destination=m[2])
    m = re.fullmatch(r"(workspace) ([1-9]|10)|(scroll) (up|down)", s)
    if m:
        return dict(action=m[1] or m[3], argument=m[2] or m[4])
