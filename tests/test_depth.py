"""Numerical and capture contracts for the scene inspector. No model download."""

from types import SimpleNamespace

import numpy as np
import pytest

from ambient import models
from ambient.desktop import depth, splats, workers
from ambient.desktop.desk_scene import display_cloud
from ambient.desktop.mapping import Screen
from ambient.desktop.splats import Reconstruction, View


@pytest.mark.parametrize("shape", [(79, 136), (127, 65), (222, 222), (1, 100)])
def test_tensor_preserves_the_mirrored_rgb_image_and_uses_whole_patches(shape):
    rgb = np.full((*shape, 3), (255, 0, 128), np.uint8)
    values = depth.tensor(rgb)
    n, c, h, w = values.shape
    assert (n, c) == (1, 3)
    assert values.dtype == np.float32 and values.flags.c_contiguous
    assert h % 14 == w % 14 == 0 and max(w, h) == depth.LONG_EDGE
    assert (h > w) == (shape[0] > shape[1])
    assert values[0, :, 0, 0] == pytest.approx([2.24891, -2.03571, 0.42649], abs=0.0001)


def test_relative_depth_is_robust_to_outliers_and_affine_scale():
    prediction = np.arange(400, dtype=np.float32).reshape(20, 20)
    prediction[0, 0] = -1e6
    prediction[-1, -1] = 1e6
    near = depth.relative(prediction, (23, 17))
    assert near.shape == (17, 23) and near.dtype == np.float32
    assert near.min() == 0 and near.max() == 1
    assert 0.45 < near[8, 11] < 0.55
    assert np.allclose(depth.relative(prediction * 1.7 + 33, (23, 17)), near, atol=1e-5)


@pytest.mark.parametrize(
    "values", [[[1, np.inf]], [[np.nan, 2]], [0, 1], [[]], [[9, 9]]]
)
def test_reject_unusable_predictions(values):
    with pytest.raises(ValueError, match="depth|Depth"):
        depth.relative(values, (10, 10))


def test_estimator_verifies_optional_model_before_loading_cpu_session(
    tmp_path, monkeypatch
):
    import onnxruntime as ort

    calls = []

    def load(path, opts, providers):
        assert path == str(tmp_path / models.DEPTH_MODEL)
        assert providers == ["CPUExecutionProvider"]
        assert opts.intra_op_num_threads == 2 and opts.inter_op_num_threads == 1
        assert opts.get_session_config_entry("session.intra_op.allow_spinning") == "0"
        calls.append("loaded")

        def run(outputs, inputs):
            assert outputs == ["predicted_depth"]
            assert inputs["pixel_values"].shape == (1, 3, 196, 392)
            return [np.arange(8, dtype=np.float32).reshape(1, 2, 4)]

        return SimpleNamespace(run=run)

    monkeypatch.setattr(ort, "InferenceSession", load)
    assert models.GROUPS["depth"] == {models.DEPTH_MODEL}
    assert models.DEPTH_MODEL in models.GROUPS["all"] - models.GROUPS["gaze"]
    with pytest.raises(ValueError, match="depth model"):
        depth.DepthEstimator(tmp_path)
    assert not list(tmp_path.iterdir())
    (tmp_path / models.DEPTH_MODEL).write_bytes(b"truncated")
    with pytest.raises(ValueError, match="depth model"):
        depth.DepthEstimator(tmp_path)
    assert not calls
    monkeypatch.setattr(models, "verify", lambda root, keys: {models.DEPTH_MODEL: "ok"})
    estimate = depth.DepthEstimator(tmp_path)
    for _ in range(2):
        result = estimate(np.zeros((50, 100, 3), np.uint8))
        assert result.shape == (50, 100)
        assert result[0, 0] == 0 and result[-1, -1] == 1
    assert calls == ["loaded"]


def test_project_undoes_backprojection_and_shows_parallax():
    near = np.array([[0.0, 0.0, 0.0], [1.0, 1.0, 1.0]], np.float32)
    points = splats.backproject(near).reshape(-1, 3)
    x, y, z = View(100, 100, 0, 0, 1).project(points, 1.0)
    assert x == pytest.approx([-1 / 3, 0, 1 / 3] * 2)
    assert y == pytest.approx([-1 / 6] * 3 + [1 / 6] * 3)
    assert 0 < z[4] < z[1]
    x, _, _ = View(100, 100, 10, 0, 1).project(points, 1.0)
    assert x[4] < 0 < x[1]


def test_gaussians_have_radial_coverage_and_nearer_color_wins():
    view = View(25, 25, 0, 0, 1)
    points = np.array(
        [(12, 12, 0.8), (12, 12, 1.1), (12, 12, -2), (-1, 2, 0.5)], np.float32
    )
    colors = np.array([(240, 5, 0), (0, 0, 255), (30, 0, 80), (255, 255, 255)])
    rgba = splats.splat(view, points.T, colors, 1.5)
    assert rgba.dtype == np.uint8
    assert rgba[12, 12].tolist() == [240, 5, 0, 255]
    assert 255 > rgba[12, 14, 3] == rgba[10, 12, 3] > rgba[12, 15, 3] > 0
    assert not rgba[2, 0].any()
    assert np.array_equal(splats.splat(view, points[::-1].T, colors[::-1], 1.5), rgba)


def layers():
    near = np.zeros((100, 160), np.float32)
    near[15:85, 50:110] = 1
    rgb = np.full((*near.shape, 3), (16, 50, 240), np.uint8)
    rgb[near > 0] = (255, 70, 20)
    return rgb, near


def test_layered_reconstruction_bounds_and_picking():
    rgb, near = layers()
    model = Reconstruction(rgb, near)
    cloud = model.cloud
    assert model.measured == near.size
    assert near.size < len(cloud.points) < 2 * near.size
    assert not cloud.near[model.measured :].any()
    view = View(640, 400, 17, 0, 1)
    (x, y, z), _, _ = cloud.project(view)
    assert z.min() > 0 and x.min() > 0 and y.min() > 0
    for i in (0, 50 * 160 + 80):
        assert model.pick("splats", view, x[i] / 640, y[i] / 400) == near.ravel()[i]
    # A disoccluded band contains copied far colors, never selectable evidence.
    extra = slice(model.measured, None)
    i = model.measured + np.argmax(x[extra])
    assert model.pick("splats", view, x[i] / 640, y[i] / 400) is None
    assert model.pick("splats", view, 0, 0) is None
    for mode in ("color", "depth", "splats"):
        assert model.pick(mode, view, 1, 0.2) is None
        assert model.pick(mode, view, 0.2, -0.01) is None


def test_rendering_focus_does_not_change_original_or_invent_anchors():
    rgb, near = layers()
    marks = {
        "Eyes": [(0.45, 0.5), (0.55, 0.5)],
        "Left palm": [(0.2, 0.5)] * 21,
        "off": [(1.2, 0.5)] * 21,
    }
    scene = splats.reconstruct(((160, 100, rgb.tobytes()), marks), lambda _: near)
    anchors = scene.landmarks()
    assert [(a["label"], a["near"]) for a in anchors] == [("Eyes", 1), ("Left palm", 0)]
    for mode in ("depth", "color"):
        all_depths = scene.render(mode, None)
        focused = scene.render(mode, None, focus=1)
        assert np.array_equal(focused[50, 80], all_depths[50, 80])
        assert focused[10, 10, :3].sum() < all_depths[10, 10, :3].sum()
        assert np.array_equal(all_depths, scene.render(mode, None))
    assert np.array_equal(scene.rgb, rgb)
    assert np.array_equal(scene.near, near)
    assert scene.render("depth", None)[0, 0, :3].tolist() == [37, 32, 83]
    assert scene.render("depth", None)[50, 70, :3].tolist() == [255, 207, 124]


def test_desk_follows_negative_and_stacked_screen_origins():
    screens = [
        Screen("portrait", -1080, 0, 1080, 1920),
        Screen("upper", 0, -900, 1600, 900),
        Screen("lower", 0, 0, 1920, 1080),
    ]
    cloud = display_cloud(screens)
    assert len(cloud.points) < 350000
    view = View(500, 400, 0, 10, 1)
    rgba, quads = cloud.render(view)
    assert rgba.shape == (400, 500, 4) and rgba[:, :, 3].any()
    assert set(quads) == {s.name for s in screens}
    assert quads["portrait"][1][0] < quads["lower"][0][0]
    assert quads["upper"][2][1] < quads["lower"][0][1]
    for corners in quads.values():
        assert all(0 < x < 1 and 0 < y < 1 and z > 0 for x, y, z in corners)
    depth_rgba, depth_quads = cloud.render(view, depth=True)
    assert depth_quads == quads and not np.array_equal(depth_rgba, rgba)


def test_camera_transfers_the_full_unmarked_frame_once_per_request_and_cancels(
    monkeypatch,
):
    frame = np.zeros((90, 160, 3), np.uint8)
    frame[:, :10] = (32, 56, 99)  # BGR, at the far left outside the crop.
    frame[:, 49:111] = (55, 9, 20)
    features = (0, 0, 0, 0, 0.25, 0.55, 0.13, 0)
    actions = {
        0: [("scene", 11)],
        100: [("scene", 12)],
        150: [("scene", 13), ("scene",)],
        200: [("scene", 14), "hide"],
        250: [("scene", 15), ("framing", "wide")],
        300: ["stop"],
    }
    messages, commands = [], ["preview"]
    times = iter(range(0, 301, 50))
    monkeypatch.setattr(workers, "now_ms", lambda: next(times))

    def send(msg):
        if msg[0] == "frame":
            commands.extend(actions.get(msg[1], []))
        messages.append(msg)

    workers.stream_camera(
        SimpleNamespace(
            send=send, poll=lambda: bool(commands), recv=lambda: commands.pop(0)
        ),
        SimpleNamespace(grab=lambda: True, retrieve=lambda: (True, frame)),
        {"id": "cam"},
        20,
        lambda rgb: (features, ""),
        None,
        "close",
    )
    frames = [m for m in messages if m[0] == "scene"]
    assert [(m[1], m[2]) for m in frames] == [(11, 50), (12, 150)]
    assert frames[0][-1] == frames[1][-1]
    (w, h, pixels), marks = frames[0][-1]
    assert (w, h) == (160, 90)
    assert pixels == frame[:, ::-1, ::-1].tobytes()  # Includes area outside Close.
    assert len(marks["Eyes"]) == 2
    for eye, sign in zip(marks["Eyes"], (-1, 1), strict=True):
        assert eye == pytest.approx(
            (1 - (48 + 63 * (0.25 + sign * 0.065)) / 160, (13 + 63 * 0.55) / 90)
        )


def test_only_new_samples_run_inference_and_only_splats_build_geometry(monkeypatch):
    rgb, near = layers()
    sample = ((160, 100, rgb.tobytes()), {"Eyes": [(0.46, 0.5), (0.54, 0.5)]})
    calls = []
    replies = []
    edges = splats.separate_edges

    def estimate(image):
        calls.append("estimate")
        assert np.array_equal(image, rgb)
        return near

    def build(*args):
        calls.append("build")
        return edges(*args)

    monkeypatch.setattr(splats, "separate_edges", build)
    monkeypatch.setattr(depth, "DepthEstimator", lambda directory: estimate)
    flat = ("depth", 1, 1, 0, 0, 1)
    color = ("color", 1, 1, 0, 0, 1)
    view = ("splats", 320, 180, 12, -5, 1)
    jobs = iter(
        [
            (flat, sample, None),
            (color, None, (0.5, 0.5)),
            (view, None, None),
            (view, None, -1),
            (flat, sample, None),
            "stop",
        ]
    )
    splats.preview(
        SimpleNamespace(send=replies.append, recv=lambda: next(jobs)), None, []
    )
    assert calls == ["estimate", "build", "estimate"]
    ready, first, focused, rotated, clear, last = replies
    assert ready == ("ready",) and first == last
    assert first[4] == 0 and first[1][:2] == (160, 100)
    assert rotated[4] > 0 and rotated[1][:2] == (320, 180)
    assert focused[-1] == rotated[-1] == 1
    assert clear[-1] is last[-1] is None


def test_one_exposure_binds_rolled_eyes_and_hand_rigs_even_outside_gaze_crop(
    monkeypatch,
):
    from tests.test_hands import result

    frame = np.zeros((90, 160, 3), np.uint8)
    times = iter([0, 50, 100])
    monkeypatch.setattr(workers, "now_ms", lambda: next(times))
    messages, commands = [], [("scene", 23)]
    features = (0, 0, 0, 0, 0.5, 0.5, 0.2, 90)

    def send(msg):
        messages.append(msg)
        if msg[0] == "hand" and msg[1] == 0:
            commands.append(("scene", 24))
        if msg[0] == "hand" and msg[1] == 50:
            commands.append("stop")

    def recognize(image, ms):
        assert image.numpy_view().shape == frame.shape
        frame[:] = (10, 30, 50)
        return result(("Right", "Open_Palm", 1)) if ms == 0 else result()

    workers.stream_camera(
        SimpleNamespace(
            send=send, poll=lambda: bool(commands), recv=lambda: commands.pop(0)
        ),
        SimpleNamespace(grab=lambda: True, retrieve=lambda: (True, frame.copy())),
        {"id": "cam"},
        20,
        lambda rgb: (features, ""),
        SimpleNamespace(recognize_for_video=recognize),
        "center",
    )
    first, second = [m for m in messages if m[0] == "scene"]
    assert first[1:3] == (23, 0) and second[1:3] == (24, 50)
    assert first[3][0][2] == bytes(90 * 160 * 3)
    assert second[3][0][2] == bytes((50, 30, 10)) * (90 * 160)
    assert second[3][1].keys() == {"Eyes"}
    marks = first[3][1]
    assert marks["Eyes"][0] == pytest.approx((0.5, 0.4))
    assert marks["Eyes"][1] == pytest.approx((0.5, 0.6))
    assert len(marks["Right palm"]) == 21
    assert marks["Right palm"][1] == pytest.approx((0.98, 0.001))


def test_landmarks_track_the_measured_surface_through_orbit_and_zoom():
    rgb, near = layers()
    wire = [(0.125, 0.5)] * 21
    wire[4] = (0.5, 0.5)
    wire[6] = (0.2, 0.5)
    wire[8] = (-0.1, 0.5)
    scene = Reconstruction(rgb, near, {"Right palm": wire})
    (flat,) = scene.landmarks()
    assert flat["near"] == 0 and flat["points"][4] == [0.5, 0.5, 1]
    assert flat["points"][8] is None
    for yaw in (-19, 19):
        view = View(640, 400, yaw, 6, 1.15)
        (projected,) = scene.landmarks(view)
        assert projected["near"] == flat["near"]
        assert projected["points"][8] is None
        assert (projected["points"][6] is None) == (yaw == 19)
        (x, y, _), _, _ = scene.cloud.project(view)
        for joint, column in [(0, 20), (4, 80)]:
            index = 50 * 160 + column
            u, v, depth = projected["points"][joint]
            assert u == pytest.approx(x[index] / 640)
            assert v == pytest.approx(y[index] / 400)
            assert scene.pick("splats", view, u, v) == depth
