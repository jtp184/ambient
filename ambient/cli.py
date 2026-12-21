import argparse
import json
import os
import shutil
import sys
import tomllib
from dataclasses import asdict
from pathlib import Path

import zmq

from .core import Event, Router
from .platforms import LinuxPreview, MacStub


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
    p.add_argument("command", choices=["doctor", "replay"])
    p.add_argument("--config", default="example.toml")
    p.add_argument("--platform", choices=["linux", "mac"], default="linux")
    a = p.parse_args()
    if a.command == "doctor":
        print(json.dumps(doctor()))
        return
    config = tomllib.loads(Path(a.config).read_text())
    outputs = config.pop("outputs", {})
    router = Router(**config)
    platform = (
        LinuxPreview(outputs or {k: k for k in router.centers})
        if a.platform == "linux"
        else MacStub()
    )
    with zmq.Context() as ctx, ctx.socket(zmq.PAIR) as tx, ctx.socket(zmq.PAIR) as rx:
        tx.bind("inproc://events")
        rx.connect("inproc://events")
        for line in sys.stdin:
            tx.send_json(asdict(Event(**json.loads(line))))
            result = router.feed(Event(**rx.recv_json()))
            print(
                json.dumps(
                    dict(
                        level=router.level,
                        gaze=router.output,
                        preview=result,
                        plan=platform.plan(result) if result else [],
                    )
                ),
                flush=True,
            )


def emit():
    p = argparse.ArgumentParser(description="Emit a replay event to stdout")
    p.add_argument("ms", type=int)
    p.add_argument("kind")
    p.add_argument("value", nargs="?", default="")
    print(json.dumps(asdict(Event(**vars(p.parse_args())))))
