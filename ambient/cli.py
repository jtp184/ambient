import argparse
import json
import os
import shutil
import sys
from dataclasses import asdict
from pathlib import Path

from .core import Event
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
    p = argparse.ArgumentParser()
    p.add_argument("command", choices=["doctor", "replay", "calibrate"])
    p.add_argument("--config", default="example.toml")
    p.add_argument("--platform", choices=["linux", "mac"], default="linux")
    a = p.parse_args()
    if a.command == "doctor":
        print(json.dumps(doctor()))
        return
    where = "configuration"
    try:
        if a.command == "calibrate":
            from .calibration import calibrate

            print(calibrate(Path(a.config).read_text(), sys.stdin))
            return
        with supervise(Path(a.config).read_text(), a.platform) as worker:
            for number, line in enumerate(sys.stdin, 1):
                where = f"line {number}"
                event = Event(**json.loads(line))
                print(json.dumps(worker.process(event)), flush=True)
    except (ValueError, TypeError, OSError, RuntimeError) as exc:
        p.error(f"{where}: {exc}")


def emit():
    p = argparse.ArgumentParser(description="Emit a replay event to stdout")
    p.add_argument("ms", type=int)
    p.add_argument("kind")
    p.add_argument("value", nargs="?", default="")
    try:
        print(json.dumps(asdict(Event(**vars(p.parse_args())))))
    except ValueError as exc:
        p.error(str(exc))
