import argparse, json, os, shutil, sys, tomllib
from dataclasses import asdict
from pathlib import Path
import zmq
from .core import Event, Router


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
    a = p.parse_args()
    if a.command == "doctor":
        print(json.dumps(doctor()))
        return
    router = Router(**tomllib.loads(Path(a.config).read_text()))
    with zmq.Context() as ctx, ctx.socket(zmq.PAIR) as tx, ctx.socket(zmq.PAIR) as rx:
        tx.bind("inproc://events")
        rx.connect("inproc://events")
        for line in sys.stdin:
            tx.send_json(asdict(Event(**json.loads(line))))
            result = router.feed(Event(**rx.recv_json()))
            print(
                json.dumps(
                    dict(level=router.level, gaze=router.output, preview=result)
                ),
                flush=True,
            )
