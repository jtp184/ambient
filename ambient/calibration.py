"""Propose a replay configuration from labeled yaw samples. Never overwrite setup."""

import json
import math
import statistics
import tomllib

from .replay import Session


def estimate(samples):
    if (
        not isinstance(samples, list)
        or len(samples) < 5
        or any(
            type(x) not in (float, int) or not math.isfinite(x) or abs(x) > 180
            for x in samples
        )
    ):
        raise ValueError("Supply at least five finite yaw angles per output in degrees")
    center = statistics.median(samples)
    spread = statistics.median(abs(x - center) for x in samples)
    return center, spread


def calibrate(config, lines):
    """Each input line contains an output name and a yaw array from one fixation."""
    session = Session(config, "linux")
    names = session.router.centers.keys()
    values = {}
    for number, line in enumerate(lines, 1):
        row = json.loads(line)
        if (
            not isinstance(row, dict)
            or set(row) != {"output", "yaw"}
            or row["output"] not in names
            or row["output"] in values
        ):
            raise ValueError(
                f"Expected one labeled fixation per configured output (line {number})"
            )
        values[row["output"]] = estimate(row["yaw"])
    if values.keys() != names:
        raise ValueError("Missing fixation for a configured output")
    ordered = sorted(values.values())
    for (left, a), (right, b) in zip(ordered, ordered[1:]):
        if right - left <= 3 + 4 * max(a, b):
            raise ValueError(
                "Yaw samples overlap the uncertainty margin. Repeat calibration."
            )
    # Reject a broad fixation even if other centers happen to be far away.
    if any(2 * mad > 15 for _, mad in ordered):
        raise ValueError("Unstable fixation")
    data = tomllib.loads(config)
    lines = [
        f"level = {session.router.level}",
        f"require_window = {str(session.router.require_window).lower()}",
        "[centers]",
    ]
    lines.extend(f"{json.dumps(k, ensure_ascii=False)} = {values[k][0]}" for k in names)
    lines.append("[outputs]")
    lines.extend(
        f"{json.dumps(k, ensure_ascii=False)} = {json.dumps(v)}"
        for k, v in data.get("outputs", {n: n for n in names}).items()
    )
    proposed = "\n".join(lines)
    Session(proposed, "linux")
    return proposed
