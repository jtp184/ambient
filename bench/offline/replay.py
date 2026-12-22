"""One stateful replay worker per session, using a private Unix socket."""

import multiprocessing as mp
import tempfile
from contextlib import contextmanager
from dataclasses import asdict
from pathlib import Path

import zmq

from ambient.config import Config
from ambient.core import Event

from .i3 import snapshot
from .platforms import LinuxPreview, MacStub


class Session:
    def __init__(self, config, platform, profile=None, overrides=()):
        self.config = Config(config)
        self.profile = self.config.default if profile is None else profile
        self.overrides = tuple(overrides)
        self.router, outputs = self.config.select(self.profile, self.overrides)
        self.outputs = outputs
        self.platform = LinuxPreview(outputs) if platform == "linux" else MacStub()

    def process(self, event):
        if event.kind == "tree":
            selected = snapshot(event.value, self.outputs)
            # Clear changed selections first so moves and swaps stay atomic.
            for name, token in selected.items():
                if (
                    self.router.windows.get(name) != token
                    or name not in self.router.windows
                ):
                    self.router.feed(Event(event.ms, "window", name + "="))
            for name, token in selected.items():
                self.router.feed(Event(event.ms, "window", f"{name}={token or ''}"))
            result = None
        elif event.kind == "profile":
            previous = self.router
            if event.ms < previous.now:
                raise ValueError("Out of order event")
            current, _ = self.config.select(event.value, self.overrides)
            current.now = event.ms
            current.speaking = previous.speaking
            current.last_utterance = previous.last_utterance
            current.held_gesture = previous.held_gesture
            current.last_code = previous.last_code
            # Require new observations instead of falling back to a monitor-only plan.
            current.windows = dict.fromkeys(previous.windows)
            self.router = current
            self.profile = event.value
            result = None
        else:
            result = self.router.feed(event)
        r = self.router
        return dict(
            level=r.level,
            gaze=r.output,
            preview=result,
            plan=self.platform.plan(result) if result else [],
            status=dict(
                profile=self.profile,
                context=r.ui.context,
                target=r.ui.target,
                playback=r.speaking,
                armed=r.now <= r.armed_until and not r.speaking,
                approval=bool(r.ui.pending),
                confirm=bool(r.pending_action),
                listening=bool(r.speech),
                attention=r.ui.attention.report(r.now) if r.level >= 3 else None,
            ),
        )


def _worker(endpoint, config, platform, profile, overrides):
    with zmq.Context() as ctx, ctx.socket(zmq.PAIR) as sock:
        sock.linger = 0
        sock.connect(endpoint)
        try:
            session = Session(config, platform, profile, overrides)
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
def supervise(config, platform, timeout=5, *, profile=None, overrides=()):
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
            target=_worker, args=(endpoint, config, platform, profile, overrides)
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
