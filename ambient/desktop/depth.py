"""CPU-only, relative inverse depth for an explicitly requested RGB preview."""

import numpy as np

from .. import models

# RGB in ImageNet order. The ViT encoder uses 14-pixel patches.
MEAN = np.array((0.485, 0.456, 0.406), np.float32)
STD = np.array((0.229, 0.224, 0.225), np.float32)
LONG_EDGE = 392


def tensor(rgb):
    """Resize to whole patches without cropping the view or swapping channels."""
    import cv2

    height, width = rgb.shape[:2]
    scale = LONG_EDGE / max(width, height)
    size = tuple(max(1, round(n * scale / 14)) * 14 for n in (width, height))
    pixels = cv2.resize(rgb, size, interpolation=cv2.INTER_CUBIC)
    normalized = (pixels.astype(np.float32) / 255 - MEAN) / STD
    return np.ascontiguousarray(normalized.transpose(2, 0, 1)[None])


def relative(prediction, size):
    """Near is 1. A few outliers must not flatten the rest of the scene."""
    import cv2

    values = np.asarray(prediction, dtype=np.float32)
    if values.ndim != 2 or not values.size or not np.isfinite(values).all():
        raise ValueError("Depth unavailable for this frame. Try another view.")
    low, high = np.percentile(values, (2, 98))
    if high - low <= 1e-5 * max(1, abs(high), abs(low)):
        raise ValueError("Too little depth variation. Try a different view.")
    near = (values - np.float32(low)) / np.float32(high - low)
    return cv2.resize(near, size, interpolation=cv2.INTER_LINEAR).clip(0, 1)


class DepthEstimator:
    """Load once in the preview worker. No downloads or camera access here."""

    def __init__(self, root):
        from .workers import require_models

        require_models(root, "depth")
        import onnxruntime as ort

        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        options.add_session_config_entry("session.intra_op.allow_spinning", "0")
        self.session = ort.InferenceSession(
            str(root / models.DEPTH_MODEL),
            options,
            providers=["CPUExecutionProvider"],
        )

    def __call__(self, rgb):
        (prediction,) = self.session.run(
            ["predicted_depth"], {"pixel_values": tensor(rgb)}
        )
        return relative(prediction[0], (rgb.shape[1], rgb.shape[0]))
