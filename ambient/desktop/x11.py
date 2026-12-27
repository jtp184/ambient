"""Narrow X11 operations that need a live window or device state."""

from contextlib import contextmanager

from Xlib import X, display, error
from Xlib.ext import xtest
from Xlib.protocol import event


@contextmanager
def connection():
    try:
        client = display.Display()
        try:
            yield client
        finally:
            client.close()
    except (
        error.XError,
        error.DisplayError,
        error.ConnectionClosedError,
        OSError,
    ) as exc:
        raise RuntimeError("The X11 display or target window changed.") from exc


class OverlayFocus:
    """Give a temporary, unmanaged window keyboard focus for its shortcuts.

    i3 ignores normal activation requests for override-redirect windows.
    Restore the previous focus only if the overlay still owns it. An explicit
    switch to another app always wins.
    """

    def __init__(self):
        self.current = None
        self.previous = None

    def activate(self, xid):
        if self.current == xid:
            return
        with connection() as client:
            before = client.get_input_focus()
            if self.current and getattr(before.focus, "id", None) != self.current:
                raise ValueError("Focus changed. Open the overlay again.")
            window = client.create_resource_object("window", xid)
            if window.get_attributes().map_state != X.IsViewable:
                raise ValueError("The overlay could not be displayed.")
            window.set_input_focus(
                X.RevertToParent, X.CurrentTime, onerror=error.CatchError()
            )
            if client.get_input_focus().focus != window:
                raise ValueError("Could not activate the overlay. Try again.")
            if not self.current:
                self.previous = before
            self.current = xid

    def release(self):
        if not self.current:
            return
        try:
            with connection() as client:
                if getattr(client.get_input_focus().focus, "id", None) == self.current:
                    client.set_input_focus(
                        self.previous.focus,
                        self.previous.revert_to,
                        X.CurrentTime,
                        onerror=error.CatchError(),
                    )
                    client.sync()
        except RuntimeError:
            # The previous window may already have closed.
            pass
        finally:
            self.current = self.previous = None


def focused_editor(client, xid):
    """Some toolkits deliver all key events to their active editor."""
    focused = client.get_input_focus().focus
    if getattr(focused, "id", None) != xid:
        raise ValueError("Focus the target editor before dictating.")
    return focused


def key_sequence(client, text):
    """Resolve the entire phrase before sending the first key."""
    if not text or not text.isascii() or not text.isprintable() or len(text) > 160:
        raise ValueError("Dictate up to 160 printable English characters.")
    keys = []
    for char in text:
        for code, level in client.keysym_to_keycodes(ord(char)):
            if level in (0, 1):
                keys.append((code, X.ShiftMask if level else 0))
                break
        else:
            raise ValueError("Your keyboard layout cannot enter this phrase.")
    return keys


def type_text(xid, text, *, check_only=False):
    """Address only the confirmed X client. Never fall back to global input."""
    with connection() as client:
        keys = key_sequence(client, text)
        editor = focused_editor(client, xid)
        if check_only:
            return
        root = client.screen().root
        if root.query_pointer().mask & ~(X.LockMask | X.Mod2Mask):
            raise ValueError(
                "Release the modifier keys and mouse buttons before typing."
            )
        failed = error.CatchError()
        for code, state in keys:
            for kind, mask in (
                (event.KeyPress, X.KeyPressMask),
                (event.KeyRelease, X.KeyReleaseMask),
            ):
                key = kind(
                    window=editor,
                    root=root,
                    child=X.NONE,
                    time=X.CurrentTime,
                    event_x=0,
                    event_y=0,
                    root_x=0,
                    root_y=0,
                    same_screen=1,
                    detail=code,
                    state=state,
                )
                editor.send_event(key, event_mask=mask, onerror=failed)
        client.sync()
        if failed.get_error():
            raise ValueError("The editor changed. Check the text before trying again.")


def pointer_inside(root, xid):
    # Walk down from the root so a popup covering the target blocks the wheel.
    window = root
    while window:
        if window.id == xid:
            return True
        window = window.query_pointer().child
    return False


def scroll(xid, position, direction):
    """Send one wheel step to the visible client under the gaze position.

    Core SendEvent wheel clicks can be silently ignored by XInput2 clients.
    Verify the receiver before using XTEST and preserve the user's pointer.
    """
    button = {"up": 4, "down": 5}[direction]
    with connection() as client:
        if not client.has_extension("XTEST"):
            raise ValueError("Scrolling requires the X11 XTEST extension.")
        root = client.screen().root
        start = root.query_pointer()
        if start.mask & ~(X.LockMask | X.Mod2Mask):
            raise ValueError(
                "Release the modifier keys and mouse buttons before scrolling."
            )
        x, y = position
        root.warp_pointer(x, y)
        try:
            if not pointer_inside(root, xid):
                raise ValueError("Look inside the window, away from menus and borders.")
            at = root.query_pointer()
            if (at.root_x, at.root_y) != position or at.mask != start.mask:
                raise ValueError("Pointer moved. Try scrolling again.")
            xtest.fake_input(client, X.ButtonPress, button)
            xtest.fake_input(client, X.ButtonRelease, button)
        finally:
            end = root.query_pointer()
            if (end.root_x, end.root_y) == position:
                root.warp_pointer(start.root_x, start.root_y)
            client.sync()


def chord_codes(client, chord):
    from Xlib import XK

    from ..effects import key_symbols

    codes = []
    shifted = False
    for symbol in key_symbols(chord):
        choices = [
            (level, code)
            for code, level in client.keysym_to_keycodes(symbol)
            if level in (0, 1) and code
        ]
        if not choices:
            raise ValueError("This shortcut is unavailable on your keyboard layout.")
        level, code = min(choices)
        if code in codes:
            raise ValueError("Two keys in this shortcut use the same physical key.")
        codes.append(code)
        # A keypad digit is normally the second symbol of a navigation key.
        # Preserve Num Lock just as a physical keypad press would.
        if not XK.XK_KP_Space <= symbol <= XK.XK_KP_Equal:
            shifted |= bool(level)
    modifier_map = client.get_modifier_mapping()
    if shifted and not set(codes).intersection(modifier_map[0]):
        shift = next((code for code in modifier_map[0] if code), None)
        if shift is None:
            raise ValueError("This shortcut needs the Shift key.")
        codes.insert(0, shift)
    # Press modifiers first even when someone enters "S+Ctrl" by hand.
    modifiers = {code for row in modifier_map for code in row if code}
    return sorted(codes, key=lambda code: code not in modifiers)


def has_keyboard_focus(client, xid):
    """A toolkit may give a child editor the X focus inside its i3 window."""
    focused = client.get_input_focus().focus
    while getattr(focused, "id", None):
        if focused.id == xid:
            return True
        focused = focused.query_tree().parent
    return False


def hotkey(xid, chord, *, check_only=False):
    """Check focus and resolve the entire chord before generating any X input."""
    with connection() as client:
        if not client.has_extension("XTEST"):
            raise ValueError("Hotkeys require the X11 XTEST extension.")
        codes = chord_codes(client, chord)
        if not has_keyboard_focus(client, xid):
            raise ValueError("Focus the target window before sending a hotkey.")
        if check_only:
            return
        if any(client.query_keymap()) or client.screen().root.query_pointer().mask & ~(
            X.LockMask | X.Mod2Mask
        ):
            raise ValueError(
                "Release the keyboard and mouse buttons before sending a hotkey."
            )
        pressed = []
        try:
            for code in codes:
                xtest.fake_input(client, X.KeyPress, code)
                pressed.append(code)
        finally:
            for code in reversed(pressed):
                xtest.fake_input(client, X.KeyRelease, code)
            client.sync()
