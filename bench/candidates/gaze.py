"""Offline appearance-based gaze features. Angles are in degrees."""

import numpy as np


def angle(logits):
    scores = np.asarray(logits, dtype=np.float64)
    if scores.shape != (1, 90) or not np.isfinite(scores).all():
        raise ValueError("Expected 90 finite angle logits")
    weights = np.exp(scores[0] - scores.max())
    return float(weights @ np.arange(90) / weights.sum() * 4 - 180)


class GazeModel:
    def __init__(self, path, threads=2):
        import onnxruntime as ort

        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        self.session = ort.InferenceSession(
            str(path), options, providers=["CPUExecutionProvider"]
        )

    def estimate(self, crop):
        from PIL import Image

        pixels = (
            np.asarray(
                crop.convert("RGB").resize((448, 448), Image.Resampling.BILINEAR),
                dtype="f",
            )
            / 255
        )
        pixels -= np.array([0.485, 0.456, 0.406], dtype="f")
        pixels /= np.array([0.229, 0.224, 0.225], dtype="f")
        batch = np.ascontiguousarray(pixels.transpose(2, 0, 1)[None])
        yaw, pitch = self.session.run(["yaw", "pitch"], {"input": batch})
        return angle(yaw), angle(pitch)
