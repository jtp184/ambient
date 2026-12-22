import argparse
import json
import os
import shutil
import sys
from dataclasses import asdict
from pathlib import Path

from .config import STARTER, Config, locate, save
from .core import Event
from .evaluation import Evaluation
from .feedback import NOTES, render, tone
from .replay import supervise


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
    }


def main():
    p = argparse.ArgumentParser(
        description="Inspect preferences and preview Ambient events offline"
    )
    commands = p.add_subparsers(dest="command", required=True)
    commands.add_parser("doctor", help="list available device hints")
    chime = commands.add_parser("chime", help="write one synthetic WAV cue to stdout")
    chime.add_argument("cue", choices=tuple(NOTES))
    for name, help_text in [
        ("config", "initialize, validate or inspect preferences"),
        ("calibrate", "propose monitor centers from stdin"),
        ("evaluate", "score labeled replay events without printing payloads"),
        ("replay", "preview JSON events from stdin"),
    ]:
        cmd = commands.add_parser(name, help=help_text)
        cmd.add_argument(
            "--config", metavar="FILE", help="TOML path (overrides AMBIENT_CONFIG)"
        )
        if name == "config":
            cmd.add_argument(
                "operation",
                choices=(
                    "init",
                    "check",
                    "show",
                    "list",
                    "path",
                    "save",
                    "diff",
                    "defaults",
                ),
                nargs="?",
                default="show",
            )
            cmd.add_argument(
                "--unset",
                action="append",
                default=[],
                metavar="KEY",
                help="remove an explicit preference with save",
            )
        if name != "calibrate":
            cmd.add_argument("--profile", help="named profile or base")
            cmd.add_argument(
                "--set",
                action="append",
                default=[],
                metavar="KEY=VALUE",
                help="repeatable TOML override, temporary unless using save",
            )
        if name == "evaluate":
            cmd.add_argument(
                "--issues",
                action="store_true",
                help="report each mismatch or missing label by line on stderr",
            )
            cmd.add_argument(
                "--strict",
                action="store_true",
                help="exit 1 for any mismatch or missing label",
            )
        if name in ("replay", "evaluate"):
            if name == "replay":
                cmd.add_argument(
                    "--format", choices=("json", "hud", "i3bar"), default="json"
                )
            cmd.add_argument("--platform", choices=["linux", "mac"], default="linux")
    a = p.parse_args()
    if a.command == "chime":
        if sys.stdout.isatty():
            p.error("Redirect WAV output to a file or pipe")
        sys.stdout.buffer.write(tone(a.cue))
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
            p.error("Use --profile and --set with show, diff, save, check or replay")
        if op == "defaults":
            from .settings import reference

            print("\n".join(reference()))
            return
        if op == "path":
            print(path.resolve())
            return
        if op == "init":
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("x", encoding="utf-8") as f:
                f.write(STARTER)
            print(path)
            return
        if not path.exists():
            raise ValueError(
                "No configuration found. Use ambient config init or specify --config FILE"
            )
        text = path.read_text(encoding="utf-8")
        if a.command == "calibrate":
            from .calibration import calibrate

            sys.stdout.write(calibrate(text, sys.stdin))
            return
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
        with supervise(text, a.platform, profile=a.profile, overrides=a.set) as worker:

            def rows():
                nonlocal where
                for number, line in enumerate(sys.stdin, 1):
                    where = f"line {number}"
                    record = json.loads(line)
                    if not isinstance(record, dict):
                        raise ValueError("Expected JSON object")
                    labels = (
                        {"expect": record.pop("expect")} if "expect" in record else {}
                    )
                    row = worker.process(Event(**record))
                    yield row, labels

            if a.command == "evaluate":
                score = Evaluation()
                for row, labels in rows():
                    outcome = score.add(row, labels)
                    if a.issues and outcome not in ("quiet", "correct"):
                        print(f"{where}: {outcome}", file=sys.stderr)
                summary = score.summary()
                print(json.dumps(summary))
                if a.strict and (summary["first_mismatch"] or summary["unlabeled"]):
                    raise SystemExit(1)
            else:
                render((row for row, _ in rows()), a.format, sys.stdout)
    except (ValueError, TypeError, OSError, RuntimeError) as exc:
        p.error(f"{where}: {exc}")


def emit():
    p = argparse.ArgumentParser(description="Emit a replay event to stdout")
    p.add_argument(
        "--utterance", type=int, help="monotonic ID shared by onset and final"
    )
    p.add_argument("ms", type=int)
    p.add_argument("kind")
    p.add_argument("value", nargs="?", default="")
    p.add_argument(
        "--stdin",
        action="store_true",
        help="read the event value from stdin, e.g. an offline tree",
    )
    try:
        args = vars(p.parse_args())
        if args.pop("stdin"):
            if args["value"]:
                p.error("Choose a value or --stdin")
            args["value"] = sys.stdin.read().rstrip("\r\n")
        event = asdict(Event(**args))
        print(json.dumps({k: v for k, v in event.items() if v is not None}))
    except ValueError as exc:
        p.error(str(exc))
