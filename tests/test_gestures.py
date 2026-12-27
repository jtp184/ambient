from ambient.core import Event, Router


def test_neutral_and_stable_thumb_after_request():
    router = Router({"left": -25, "right": 25}, 3)
    router.feed(Event(0, "target", "agent"))

    def sequence(labels):
        return [router.feed(Event(router.now + 100, "hand", label)) for label in labels]

    up = "Thumb_Up"
    neutral = "None"
    assert not any(sequence([neutral, neutral, up, up]))
    router.feed(Event(router.now, "approval", "one"))
    assert not any(sequence([up] * 8 + [neutral, up, up, up]))
    assert not any(sequence([neutral, neutral, up, "Unknown", up, up]))
    assert sequence([up]) == [dict(action="decision", request="one", allow=True)]
    router.feed(Event(router.now, "approval", "two"))
    assert not any(sequence([up] * 5 + [neutral, neutral, up, up]))
    router.feed(Event(router.now + 300, "hand", up))
    assert not any(sequence([up] * 5))
    assert router.ui.pending
    sequence([neutral, neutral, "Open_Palm", "Open_Palm"])
    assert router.ui.pending
    sequence(["Open_Palm"])
    assert not router.ui.pending


def test_duplicate_hand_frames():
    r = Router({"a": 0, "b": 30}, 3)
    r.feed(Event(1, "target", "agent"))
    r.feed(Event(2, "approval", "pending"))
    for t in (100, 200):
        r.feed(Event(t, "hand", "None"))
    for _ in range(10):
        assert not r.feed(Event(300, "hand", "Thumb_Down"))
    r.feed(Event(400, "hand", "Thumb_Down"))
    assert r.feed(Event(500, "hand", "Thumb_Down"))["allow"] is False
