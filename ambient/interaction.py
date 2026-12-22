"""Pure replay policy. No external calls or approval delivery."""

import re

from .attention import Attention


class Interaction:
    def __init__(self, settings):
        self.target = settings.feedback.target
        self.context = "desk"
        self.pending = None
        self.verbal = settings.feedback.voice == "verbal"
        self.attention = Attention(settings)

    def handle(self, e, router):
        high = router.level >= 3
        if high:
            self.attention.observe(e, router.output)
        if e.kind == "target" and e.value in ("os", "agent"):
            self.target = e.value
            self.pending = None
            router.cancel()
        elif e.kind == "voice":
            self.verbal = e.value == "verbal"
        elif (
            e.kind == "approval"
            and self.target == "agent"
            and re.fullmatch(r"[a-zA-Z0-9_-]{1,64}", e.value)
        ):
            router.cancel()
            if self.pending:
                return dict(action="busy", request=e.value)
            router.hands.reset()
            self.pending = (e.value, e.ms + router.settings.timing.approval_ms)
            return dict(action="chime", request=e.value)
        elif high and e.kind == "code":
            if e.value in ("ambient://context/desk", "ambient://context/bench"):
                context = e.value.split("/")[-1]
                router.reset(3 if context == "bench" else 2)
                router.ui.context = context
                return dict(action="context", name=context)
            if re.fullmatch(r"ambient://part/[A-Za-z0-9_-]{1,48}", e.value):
                return dict(action="part", name=e.value.split("/")[-1])
        elif e.kind == "notice":
            if high and self.attention.report(e.ms)["recent_input"]:
                return dict(action="suppress")
            return dict(
                action="speak" if self.verbal and not router.speaking else "hud",
                text=e.value,
            )
        elif high and e.kind == "gesture" and not router.speaking:
            if e.value == "Open_Palm":
                router.cancel()
                self.pending = None
            if e.value in ("Thumb_Up", "Thumb_Down") and self.pending:
                router.cancel()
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
