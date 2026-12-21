"""Pure replay policy. No external calls or approval delivery."""

import re


class Interaction:
    def __init__(self):
        self.target = "os"
        self.context = "desk"
        self.pending = None
        self.speaking = False
        self.verbal = False
        self.busy_until = -1
        self.last_code = None

    def handle(self, e, router):
        high = router.level >= 3
        if e.kind == "target" and e.value in ("os", "agent"):
            self.target = e.value
            self.pending = None
            router.cancel()
        elif e.kind == "voice":
            self.verbal = e.value == "verbal"
        elif e.kind == "playback":
            self.speaking = e.value == "start"
            router.cancel()
        elif (
            e.kind == "approval"
            and self.target == "agent"
            and re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", e.value)
        ):
            router.cancel()
            self.pending = (e.value, e.ms + 10000)
            return dict(action="chime", request=e.value)
        elif high and e.kind == "code":
            if e.value != self.last_code:
                self.last_code = e.value
                if e.value in ("ambient://context/desk", "ambient://context/bench"):
                    context = e.value.split("/")[-1]
                    router.reset(3 if context == "bench" else 2)
                    router.ui.context = context
                    return dict(action="context", name=context)
                if re.fullmatch(r"ambient://part/[A-Za-z0-9_-]{1,48}", e.value):
                    return dict(action="part", name=e.value.split("/")[-1])
        elif high and e.kind == "input":
            self.busy_until = e.ms + 1500
        elif e.kind == "notice":
            if e.ms <= self.busy_until and high:
                return dict(action="suppress")
            return dict(
                action="speak" if self.verbal and not self.speaking else "hud",
                text=e.value,
            )
        elif high and e.kind == "gesture" and not self.speaking:
            if e.value == "Open_Palm":
                router.cancel()
            if e.value in ("Thumb_Up", "Thumb_Down") and self.pending:
                return self.answer(e.value == "Thumb_Up", e.ms)

    def answer(self, allow, now):
        request, expires = self.pending
        self.pending = None
        if now <= expires:
            return dict(action="decision", request=request, allow=allow)

    def dictate(self, text, now):
        if not text.strip() or not text.isprintable() or "[unk]" in text.lower():
            return
        if self.pending:
            if text.lower() in ("approve", "deny"):
                return self.answer(text.lower() == "approve", now)
            return
        if text.lower() not in ("approve", "deny"):
            return dict(action="prompt", text=text)
