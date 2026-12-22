from contextlib import contextmanager

import numpy as np
import pytest

from bench.candidates.vision import FramePool


@contextmanager
def factory(kind):
    def process(frame):
        assert not frame.flags.writeable
        if frame[0, 0, 0] == 255:
            raise ValueError("bad input")
        return int(frame.sum())

    yield process


def test_levels_and_destruction():
    frame = np.ones((4, 5, 3), np.uint8)
    with FramePool(frame.shape, factory) as pool:
        assert not pool.submit(0, 1)
        assert pool.memory is None
        assert pool.submit(1, 2, frame) == {"face": 60}
        assert not any(pool.memory.buf)
        frame.fill(2)
        assert pool.submit(10, 3, frame) == {"hands": 120, "qr": 120}
        assert pool.submit(110, 3, frame) == {"hands": 120, "face": 120}
        assert set(pool.submit(510, 4, frame)) == {"hands", "qr", "face"}
        pool.submit(530, 2, frame)
        assert set(pool.workers) == {"face"}
        pool.submit(600, 0)
        assert not pool.workers and pool.memory is None


def test_worker_failure_cleans_up():
    frame = np.full((3, 3, 3), 255, np.uint8)
    with FramePool(frame.shape, factory) as pool:
        with pytest.raises(RuntimeError, match="face"):
            pool.submit(1, 2, frame)
        assert pool.memory is None and not pool.workers


def test_timeout_releases_memory():
    from multiprocessing.shared_memory import SharedMemory

    frame = np.ones((3, 3, 3), np.uint8)
    with FramePool(frame.shape, factory) as pool:
        pool.submit(0, 2, frame)
        name = pool.memory.name
        pool.timeout = 0
        with pytest.raises(TimeoutError):
            pool.submit(100, 3, frame)
        assert not pool.workers and pool.memory is None
        with pytest.raises(FileNotFoundError):
            SharedMemory(name)
