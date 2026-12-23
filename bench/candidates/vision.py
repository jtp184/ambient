"""Level-controlled offline frame fan-out with one in-flight RGB buffer."""

import multiprocessing as mp
import time
from contextlib import suppress
from multiprocessing.shared_memory import SharedMemory

import numpy as np

# Minimum attention level and minimum period in milliseconds.
SCHEDULE = {"face": (2, 66), "hands": (3, 100), "qr": (3, 500)}


def _worker(name, shape, pipe, factory, kind):
    memory = SharedMemory(name)
    frame = np.ndarray(shape, np.uint8, buffer=memory.buf)
    frame.flags.writeable = False
    try:
        with factory(kind) as process:
            pipe.send(("ready", None))
            while (seq := pipe.recv()) is not None:
                pipe.send((seq, process(frame)))
    except Exception as exc:
        # A startup timeout can close the parent end before "ready" is sent.
        with suppress(BrokenPipeError, ConnectionResetError):
            pipe.send(("error", type(exc).__name__))
    finally:
        pipe.close()
        del frame
        memory.close()


class FramePool:
    """Use as a context manager. Workers must return metadata only."""

    def __init__(self, shape, factory, timeout=15):
        if len(shape) != 3 or shape[2] != 3 or any(d <= 0 for d in shape):
            raise ValueError("Expected H x W x 3")
        self.shape = shape
        self.factory = factory
        self.timeout = timeout
        self.memory = None
        self.workers = {}
        self.last = {}
        self.now = -1
        self.sequence = 0

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()

    def _stop(self, kind):
        proc, pipe = self.workers.pop(kind)
        self.last.pop(kind, None)
        try:
            pipe.send(None)
        except (BrokenPipeError, OSError):
            pass
        pipe.close()
        proc.join(1)
        if proc.is_alive():
            proc.kill()
            proc.join()
        proc.close()

    def close(self):
        for kind in list(self.workers):
            self._stop(kind)
        if self.memory is not None:
            np.ndarray(self.shape, np.uint8, buffer=self.memory.buf).fill(0)
            self.memory.close()
            self.memory.unlink()
            self.memory = None

    def _receive(self, kind, expected, deadline):
        pipe = self.workers[kind][1]
        if not pipe.poll(max(0, deadline - time.monotonic())):
            raise TimeoutError(f"{kind} worker timed out")
        seq, value = pipe.recv()
        if seq != expected:
            raise RuntimeError(f"{kind} worker failed ({value})")
        return value

    def _start(self, kind):
        ctx = mp.get_context("spawn")
        parent, child = ctx.Pipe()
        proc = ctx.Process(
            target=_worker,
            args=(self.memory.name, self.shape, child, self.factory, kind),
        )
        proc.start()
        child.close()
        self.workers[kind] = (proc, parent)

    def submit(self, ms, level, frame=None):
        if (
            type(level) is not int
            or level not in range(5)
            or type(ms) is not int
            or ms < 0
            or ms < self.now
        ):
            raise ValueError("Invalid level or timestamp")
        self.now = ms
        if level < 2:
            self.close()
            return {}
        if (
            not isinstance(frame, np.ndarray)
            or frame.shape != self.shape
            or frame.dtype != np.uint8
        ):
            raise ValueError("Unexpected RGB frame")
        try:
            if self.memory is None:
                self.memory = SharedMemory(create=True, size=frame.nbytes)
            pending = []
            active = []
            for kind, (minimum, period) in SCHEDULE.items():
                if level < minimum:
                    if kind in self.workers:
                        self._stop(kind)
                    continue
                if kind not in self.workers:
                    self._start(kind)
                    pending.append(kind)
                if kind not in self.last or ms - self.last[kind] >= period:
                    active.append(kind)
            deadline = time.monotonic() + self.timeout
            for kind in pending:
                self._receive(kind, "ready", deadline)
            if not active:
                return {}
            self.sequence += 1
            np.ndarray(self.shape, np.uint8, buffer=self.memory.buf)[:] = frame
            for kind in active:
                self.workers[kind][1].send(self.sequence)
            deadline = time.monotonic() + self.timeout
            results = {k: self._receive(k, self.sequence, deadline) for k in active}
            self.last.update(dict.fromkeys(active, ms))
            return results
        except BaseException:
            self.close()
            raise
        finally:
            if self.memory is not None:
                np.ndarray(self.shape, np.uint8, buffer=self.memory.buf).fill(0)
