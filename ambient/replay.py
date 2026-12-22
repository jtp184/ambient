"""One stateful replay worker per session, using a private Unix socket."""

import multiprocessing as mp
import tempfile
import tomllib
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path

import zmq

from .core import Event, Router
from .platforms import LinuxPreview, MacStub
from .settings import Settings


class Session:
    def __init__(self, config, platform):
        data = tomllib.loads(config)
        outputs = data.pop("outputs", None)
        if "centers" not in data:
            raise ValueError("Missing [centers] table")
        base = {
            k: data.pop(k) for k in ("centers", "level", "require_window") if k in data
        }
        self.router = Router(**base, settings=Settings.read(data))
        centers = self.router.centers
        if outputs is None:
            outputs = {name: name for name in centers}
        if (
            not isinstance(outputs, dict)
            or outputs.keys() != centers.keys()
            or len(set(outputs.values())) != len(centers)
        ):
            raise ValueError("Map each calibrated center to one distinct output")
        self.platform = LinuxPreview(outputs) if platform == "linux" else MacStub()

    def process(self, event):
        r = self.router
        result = r.feed(event)
        return dict(
            level=r.level,
            gaze=r.output,
            preview=result,
            plan=self.platform.plan(result) if result else [],
            status=dict(
                context=r.ui.context,
                target=r.ui.target,
                playback=r.speaking,
                armed=r.now <= r.armed_until and not r.speaking,
                approval=bool(r.ui.pending),
                attention=r.ui.attention.report(r.now) if r.level >= 3 else None,
            ),
        )


def _worker(endpoint, config, platform):
    with zmq.Context() as ctx, ctx.socket(zmq.PAIR) as sock:
        sock.linger = 0
        sock.connect(endpoint)
        try:
            session = Session(config, platform)
            sock.send_json(dict(ready=True))
            while (data := sock.recv_json()) is not None:
                sock.send_json(session.process(Event(**data)))
        except (TypeError, ValueError, OverflowError) as exc:
            sock.send_json(dict(error=str(exc)))
            sock.recv_json()  # wait for supervisor shutdown


class Worker:
    def __init__(self, proc, sock, timeout):
        self.proc = proc
        self.sock = sock
        self.timeout = timeout

    def receive(self):
        import time

        deadline = time.monotonic() + self.timeout
        while not self.sock.poll(50, zmq.POLLIN):
            if not self.proc.is_alive():
                raise RuntimeError("Replay worker exited")
            if time.monotonic() >= deadline:
                raise TimeoutError("Replay worker timed out")
        reply = self.sock.recv_json()
        if "error" in reply:
            raise ValueError(reply["error"])
        return reply

    def process(self, event):
        if not self.proc.is_alive():
            raise RuntimeError("Replay worker exited")
        self.sock.send_json(asdict(event))
        return self.receive()


@contextmanager
def supervise(config, platform, timeout=5):
    with (
        tempfile.TemporaryDirectory(prefix="ambient-") as folder,
        zmq.Context() as ctx,
        ctx.socket(zmq.PAIR) as sock,
    ):
        endpoint = "ipc://" + str(Path(folder) / "events")
        sock.linger = 0
        sock.sndtimeo = 1000
        sock.bind(endpoint)
        proc = mp.get_context("spawn").Process(
            target=_worker, args=(endpoint, config, platform)
        )
        proc.start()
        try:
            worker = Worker(proc, sock, timeout)
            worker.receive()
            yield worker
        finally:
            if proc.is_alive():
                try:
                    sock.send_json(None, flags=zmq.NOBLOCK)
                except zmq.Again:
                    pass
            proc.join(1)
            if proc.is_alive():
                proc.terminate()
                proc.join(1)
            if proc.is_alive():
                proc.kill()
                proc.join()
