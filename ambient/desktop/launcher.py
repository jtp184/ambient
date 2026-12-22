"""Install a user-owned application menu entry for the current environment."""

import os
import sys
import tempfile
from pathlib import Path

MARKER = "X-Ambient-Managed=true"


def launcher_path():
    folder = os.getenv("XDG_DATA_HOME") or Path.home() / ".local/share"
    return Path(folder) / "applications/ambient.desktop"


def entry():
    # Keep the interpreter's environment even if the launcher has no PATH
    # entry for it. Desktop Exec handles double quotes and field codes.
    script = Path(sys.argv[0])
    executable = (
        script.resolve()
        if script.name == "ambient"
        else Path(sys.executable).with_name("ambient")
    )
    icon = Path(__file__).resolve().parents[1] / "ui/ambient.svg"
    if not executable.is_file() or not os.access(executable, os.X_OK):
        raise ValueError("Install ambient-local before creating its launcher.")
    if not all(str(p).isprintable() for p in (executable, icon)):
        raise ValueError("Choose an installation path without control characters.")
    quoted = str(executable).replace("%", "%%")
    for char in ("\\", '"', "$", chr(96)):
        quoted = quoted.replace(char, "\\" + char)
    quoted = quoted.replace("\\", "\\\\")
    icon_path = str(icon).replace("\\", "\\\\")
    return f"""[Desktop Entry]
Type=Application
Name=Ambient
Comment=Point and focus with camera gaze and voice
Exec="{quoted}" desktop
Icon={icon_path}
Terminal=false
Categories=Utility;Accessibility;
Keywords=Gaze;Camera;Pointer;Voice;
StartupWMClass=Ambient
{MARKER}
"""


def update(remove=False):
    path = launcher_path()
    if path.is_symlink() or (
        path.exists() and MARKER not in path.read_text().splitlines()
    ):
        raise ValueError(f"Another application owns {path}.")
    if remove:
        path.unlink(missing_ok=True)
        return path
    contents = entry()
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temp = Path(stream.name)
    try:
        temp.write_text(contents, encoding="utf-8")
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    return path
