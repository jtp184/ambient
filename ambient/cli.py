import argparse
import json
import os
import shutil
import sys
from pathlib import Path

from .config import STARTER, Config, locate, save, write_settings
from .desktop.controls import ACTIONS, request


def doctor():
    return {
        "camera": [
            str(p) for p in Path("/dev").glob("video*") if os.access(p, os.R_OK)
        ],
        "capture_nodes": [
            str(p) for p in Path("/dev/snd").glob("pcm*c") if os.access(p, os.R_OK)
        ],
        "uinput": os.access("/dev/uinput", os.W_OK),
        "i3_socket": bool(
            os.getenv("I3SOCK") and Path(os.environ["I3SOCK"]).is_socket()
        ),
        "i3_msg": bool(shutil.which("i3-msg")),
        "audio_player": bool(shutil.which("paplay") or shutil.which("aplay")),
        "espeak_ng": bool(shutil.which("espeak-ng")),
        "playerctl": bool(shutil.which("playerctl")),
    }


def main():
    p = argparse.ArgumentParser(
        description="Local gaze and voice control. Run ambient to open the desktop app."
    )
    commands = p.add_subparsers(dest="command")
    desktop = commands.add_parser("desktop", help="open the camera and gaze workspace")
    desktop.add_argument("--config", metavar="FILE", help="personal TOML path")
    desktop.add_argument("--profile", help="initial profile")
    desktop.add_argument(
        "--compact", action="store_true", help="show the floating dock with sensors off"
    )
    launcher = commands.add_parser(
        "launcher", help="add or remove Ambient in your application menu"
    )
    launcher.add_argument("operation", choices=("install", "remove", "path"))
    models = commands.add_parser(
        "models", help="verify or download local desktop models"
    )
    models.add_argument(
        "operation", choices=("check", "get", "path"), default="check", nargs="?"
    )
    models.add_argument(
        "group",
        choices=("gaze", "voice", "hands", "speech", "all"),
        default="gaze",
        nargs="?",
    )
    models.add_argument("--directory", type=Path, help="override AMBIENT_MODELS")
    commands.add_parser("doctor", help="list available device hints")
    controls = commands.add_parser(
        "control", help="send a shortcut to the running desktop app"
    )
    controls.add_argument("action", choices=ACTIONS)
    config = commands.add_parser(
        "config", help="initialize, validate or inspect preferences"
    )
    config.add_argument(
        "operation",
        choices=("init", "check", "show", "list", "path", "save", "diff", "defaults"),
        nargs="?",
        default="show",
    )
    config.add_argument("--config", metavar="FILE", help="personal TOML path")
    config.add_argument("--profile", help="named profile or base")
    config.add_argument(
        "--set",
        action="append",
        default=[],
        metavar="KEY=VALUE",
        help="repeatable TOML override, temporary unless using save",
    )
    config.add_argument(
        "--unset",
        action="append",
        default=[],
        metavar="KEY",
        help="remove an explicit preference with save",
    )
    a = p.parse_args()
    if a.command == "launcher":
        from .desktop.launcher import launcher_path, update

        try:
            if a.operation == "path":
                print(launcher_path())
            else:
                path = update(remove=a.operation == "remove")
                print("Installed" if a.operation == "install" else "Removed", path)
        except (ValueError, OSError) as exc:
            p.error(str(exc))
        return
    if a.command in (None, "desktop"):
        try:
            from .desktop.app import launch

            return launch(
                locate(getattr(a, "config", None), creating=True),
                getattr(a, "profile", None),
                compact=getattr(a, "compact", False),
            )
        except ImportError as exc:
            p.error(
                f"Desktop component unavailable ({exc}). Reinstall ambient-local or run ambient --help."
            )
        except (ValueError, TypeError, OSError, RuntimeError) as exc:
            p.error(str(exc))
    if a.command == "models":
        import tarfile

        from . import models

        root = (a.directory or models.directory()).expanduser()
        if a.operation == "path":
            print(root)
            return
        try:
            if not models.check(root, models.GROUPS[a.group], a.operation == "get"):
                print(
                    f"Check {root}. Use ambient models get {a.group} for missing files. Mismatches are never overwritten.",
                    file=sys.stderr,
                )
                return 1
        except (ValueError, OSError, tarfile.TarError) as exc:
            p.error(f"{root}: {exc}")
        return
    if a.command == "control":
        try:
            reply = request(a.action)
        except (OSError, ValueError, RuntimeError) as exc:
            p.error(str(exc))
        if "error" in reply:
            p.error(reply["error"])
        print(json.dumps(reply))
        return
    if a.command == "doctor":
        print(json.dumps(doctor()))
        return
    op = getattr(a, "operation", None)
    path = locate(a.config, creating=op in ("init", "save"))
    where = str(path)
    try:
        if getattr(a, "unset", []) and op != "save":
            p.error("--unset requires config save")
        if op in ("path", "init", "list", "defaults") and (a.profile or a.set):
            p.error("Use --profile and --set with show, diff, save, or check")
        if op == "defaults":
            from .settings import reference

            print("\n".join(reference()))
            return
        if op == "path":
            print(path.resolve())
            return
        if op == "init":
            write_settings(path, None, STARTER)
            print(path)
            return
        if not path.exists():
            raise ValueError(
                "No configuration found. Use ambient config init or specify --config FILE"
            )
        text = path.read_text(encoding="utf-8")
        if op == "save":
            save(path, text, a.profile, a.set, a.unset)
            print(f"Saved {path} ({a.profile or 'base'})")
            return
        config = Config(text)
        if op == "list":
            for name in ["base", *config.profiles]:
                print(name + (" (default)" if name == config.default else ""))
            return
        if op == "diff":
            sys.stdout.write(
                config.diff(a.profile, a.set) or "No differences from base.\n"
            )
            return
        if op == "show":
            sys.stdout.write(config.render(a.profile, a.set))
            return
        if op == "check":
            config.select(a.profile, a.set)
            print(
                f"Valid {path} (profile {a.profile or config.default}, {len(config.profiles)} named profiles)"
            )
            return
    except (ValueError, TypeError, OSError, RuntimeError) as exc:
        p.error(f"{where}: {exc}")
