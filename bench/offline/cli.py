"""Offline recordings and device-free evaluation. Never starts a desktop session."""

import argparse
import json
import sys
from dataclasses import asdict
from pathlib import Path

from ambient.config import Config
from ambient.core import Event
from ambient.feedback import NOTES, tone

from .evaluation import Evaluation
from .feedback import render
from .replay import supervise


def main():
    p = argparse.ArgumentParser(
        prog="python -m bench", description="Inspect, replay and score local fixtures"
    )
    commands = p.add_subparsers(dest="command", required=True)
    commands.add_parser("emit", help="emit a replay event to stdout", add_help=False)
    if sys.argv[1:2] == ["emit"]:
        return emit(sys.argv[2:])
    chime = commands.add_parser("chime", help="write one synthetic WAV cue to stdout")
    chime.add_argument("cue", choices=tuple(NOTES))
    for name, help_text in [
        ("calibrate", "propose monitor centers from stdin"),
        ("evaluate", "score labeled replay events without printing payloads"),
        ("replay", "preview JSON events from stdin"),
    ]:
        cmd = commands.add_parser(name, help=help_text)
        cmd.add_argument(
            "--config", metavar="FILE", help="TOML path (defaults to the lab example)"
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
                "files",
                nargs="*",
                type=Path,
                metavar="FILE",
                help="score each JSONL file independently (default: stdin)",
            )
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
    path = (
        Path(a.config).expanduser()
        if a.config
        else Path(__file__).resolve().parents[1] / "examples" / "example.toml"
    )
    where = str(path)
    try:
        text = path.read_text(encoding="utf-8")
        if a.command == "calibrate":
            from .calibration import calibrate

            sys.stdout.write(calibrate(text, sys.stdin))
            return
        Config(text)
        if a.command == "evaluate" and a.files:
            failed = False
            for source in a.files:
                where = str(source)
                with source.open(encoding="utf-8") as stream:
                    failed |= run_stream(a, text, stream, str(source))
            if failed:
                raise SystemExit(1)
        elif run_stream(a, text, sys.stdin):
            raise SystemExit(1)
    except (ValueError, TypeError, OSError, RuntimeError) as exc:
        p.error(f"{where}: {exc}")


def run_stream(args, text, stream, source=None):
    """Run one independent recording and return whether strict scoring failed."""
    with supervise(
        text, args.platform, profile=args.profile, overrides=args.set
    ) as worker:

        def rows():
            for number, line in enumerate(stream, 1):
                try:
                    record = json.loads(line)
                    if not isinstance(record, dict):
                        raise TypeError("Expected JSON object")
                    labels = (
                        {"expect": record.pop("expect")} if "expect" in record else {}
                    )
                    row = worker.process(Event(**record))
                    yield number, row, labels
                except (ValueError, TypeError, RuntimeError, OSError) as exc:
                    raise ValueError(f"line {number}: {exc}") from exc

        if args.command == "replay":
            render((row for _, row, _ in rows()), args.format, sys.stdout)
            return False

        score = Evaluation()
        for number, row, labels in rows():
            try:
                outcome = score.add(row, labels)
            except ValueError as exc:
                raise ValueError(f"line {number}: {exc}") from exc
            if args.issues and outcome not in ("quiet", "correct"):
                prefix = f"{source}: " if source else ""
                print(f"{prefix}line {number}: {outcome}", file=sys.stderr)
        summary = score.summary()
        if source:
            summary["file"] = source
        print(json.dumps(summary), flush=True)
        return args.strict and bool(summary["first_mismatch"] or summary["unlabeled"])


def emit(argv):
    p = argparse.ArgumentParser(
        prog="python -m bench emit", description="Emit a replay event to stdout"
    )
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
        args = vars(p.parse_args(argv))
        if args.pop("stdin"):
            if args["value"]:
                p.error("Choose a value or --stdin")
            args["value"] = sys.stdin.read().rstrip("\r\n")
        event = asdict(Event(**args))
        print(json.dumps({k: v for k, v in event.items() if v is not None}))
    except ValueError as exc:
        p.error(str(exc))
