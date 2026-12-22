"""On-demand point selection in the same normalized coordinates as the frame."""

import math
from dataclasses import dataclass


@dataclass(frozen=True)
class Detection:
    label: str
    score: float
    left: float
    top: float
    right: float
    bottom: float

    @classmethod
    def from_mediapipe(cls, item, width, height):
        category = item.categories[0]
        box = item.bounding_box
        return cls(
            category.category_name,
            category.score,
            box.origin_x / width,
            box.origin_y / height,
            (box.origin_x + box.width) / width,
            (box.origin_y + box.height) / height,
        )


def identify(detections, x, y, threshold=0.45):
    """Abstain on background, overlapping objects or invalid pointing data."""
    if not (0 <= x <= 1 and 0 <= y <= 1 and 0 <= threshold <= 1):
        return
    candidate = None
    for d in detections:
        if not d.label or not threshold <= d.score <= 1:
            continue
        if not all(map(math.isfinite, (d.left, d.right, d.top, d.bottom))):
            continue
        if d.left <= x < d.right and d.top <= y < d.bottom:
            if candidate is not None:
                return
            candidate = d
    return candidate
