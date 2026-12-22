"""A private, per-user local socket for i3 bindings. No sensor start or arbitrary events."""

import json
import os
import socket
import tempfile
from pathlib import Path

ACTIONS = (
    "status",
    "show",
    "arm",
    "point",
    "lens",
    "focus",
    "display",
    "confirm",
    "cancel",
    "stop",
)
KEYS = {
    "space": "arm",
    "g": "point",
    "z": "lens",
    "f": "focus",
    "d": "display",
    "Return": "confirm",
    "Escape": "cancel",
    "p": "stop",
}


def address():
    root = Path(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir())
    folder = root / f"ambient-{os.getuid()}"
    folder.mkdir(mode=0o700, exist_ok=True)
    st = folder.lstat()
    if folder.is_symlink() or st.st_uid != os.getuid() or st.st_mode & 0o077:
        raise ValueError("Ambient needs a private runtime directory.")
    return folder / "desktop.sock"


def request(command):
    if command not in ACTIONS:
        raise ValueError("Unknown desktop control")
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as client:
        client.settimeout(2)
        try:
            client.connect(str(address()))
        except (ConnectionRefusedError, FileNotFoundError) as exc:
            raise RuntimeError("Start Ambient on your desktop first.") from exc
        client.sendall(command.encode("ascii"))
        return json.loads(client.recv(4096))


class ControlSocket:
    def __init__(self, callback):
        from PySide6.QtCore import QSocketNotifier

        self.callback = callback
        self.path = address()
        self.socket = socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET)
        self.socket.setblocking(False)
        if self.path.exists():
            try:
                request("show")
            except RuntimeError:
                self.path.unlink(missing_ok=True)
            else:
                self.socket.close()
                raise FileExistsError("Ambient is already running")
        self.socket.bind(str(self.path))
        self.socket.listen(8)
        self.notifier = QSocketNotifier(self.socket.fileno(), QSocketNotifier.Type.Read)
        self.notifier.activated.connect(self.read)

    def read(self):
        try:
            client, _ = self.socket.accept()
        except BlockingIOError:
            return
        with client:
            client.settimeout(0.05)
            try:
                command = client.recv(64).decode("ascii")
                if command in ACTIONS:
                    response = self.callback(command)
                else:
                    response = {"error": "Unknown desktop control"}
                client.sendall(json.dumps(response).encode())
            except (OSError, UnicodeError):
                pass

    def close(self):
        self.notifier.setEnabled(False)
        self.socket.close()
        self.path.unlink(missing_ok=True)


class Shortcuts:
    """Register only the explicit X11 combinations, only while the camera is on."""

    def __init__(self, modifiers, callback):
        from PySide6.QtCore import QSocketNotifier
        from Xlib import XK, X, display, error

        self.callback = callback
        self.display = display.Display()
        self.root = self.display.screen().root
        mask = {
            "Ctrl+Alt": X.ControlMask | X.Mod1Mask,
            "Super+Alt": X.Mod4Mask | X.Mod1Mask,
            "Super+Shift": X.Mod4Mask | X.ShiftMask,
        }[modifiers]
        num = self.display.keysym_to_keycode(XK.string_to_keysym("Num_Lock"))
        num_mask = next(
            (
                1 << i
                for i, group in enumerate(self.display.get_modifier_mapping())
                if num in group
            ),
            0,
        )
        self.keys, self.failed = {}, []
        for symbol, action in KEYS.items():
            code = self.display.keysym_to_keycode(XK.string_to_keysym(symbol))
            if not code:
                self.failed.append(action)
                continue
            errors = error.CatchError(error.BadAccess)
            combos = {
                mask,
                mask | num_mask,
                mask | X.LockMask,
                mask | num_mask | X.LockMask,
            }
            for combo in combos:
                self.root.grab_key(
                    code, combo, False, X.GrabModeAsync, X.GrabModeAsync, onerror=errors
                )
            self.display.sync()
            if errors.get_error():
                for combo in combos:
                    self.root.ungrab_key(code, combo)
                self.failed.append(action)
            else:
                self.keys[code] = action
        self.display.flush()
        self.last_release = None
        self.notifier = QSocketNotifier(
            self.display.fileno(), QSocketNotifier.Type.Read
        )
        self.notifier.activated.connect(self.read)

    def read(self):
        from Xlib import X

        while self.display and self.display.pending_events():
            event = self.display.next_event()
            if event.type == X.KeyRelease:
                self.last_release = event.detail, event.time
            if (
                event.type == X.KeyPress
                and (event.detail, event.time) != self.last_release
            ):
                if action := self.keys.get(event.detail):
                    self.callback(action)

    def close(self):
        self.notifier.setEnabled(False)
        self.display.close()
        self.display = None
