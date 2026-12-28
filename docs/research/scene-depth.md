# Depth and scene reconstruction in Ambient 0.4

**Decision.** Use the logical monitor rectangles to draw a 3D desk. For the optional camera inspector, estimate relative depth with Depth Anything V2 Small and render a single mirrored frame as Gaussian splats. Keep them as two independent views. A webcam facing the user usually cannot see the monitors behind it. The desktop layout supplies their coordinates directly.

[Try it in Workspace](../configuration.md#3d-scene-and-camera-depth) · [Screenshots](../screenshots/README.md#scene-previews) · [Reproduce the benchmark](../../bench/README.md#scene-depth)

## What fits a local desktop

Ambient already ships ONNX Runtime, NumPy and an OpenCV dependency through MediaPipe. The target machine has a Ryzen 5 5600X and no CUDA requirement. Camera startup, gaze and desktop actions must remain independent of the optional preview. These are design comparisons. Only the selected model and Ambient’s renderer were timed here.

| Option | Relevant evidence | Fit for this alpha |
| --- | --- | --- |
| [Depth Anything V2 Small](https://github.com/DepthAnything/Depth-Anything-V2#license) | The 24.8M parameter Small checkpoint estimates relative depth and has an Apache 2.0 license. The larger checkpoints use CC BY-NC 4.0. A [community ONNX export](https://huggingface.co/onnx-community/depth-anything-v2-small/blob/main/onnx/model_quantized.onnx) is available. | Selected. The quantized graph is 27.3 MB and accepts variable image sizes on the existing CPU runtime. |
| [MiDaS](https://github.com/isl-org/MiDaS) | MIT-licensed relative depth models include a small ONNX option. The project is archived. | A useful comparison for a future low-power CPU trial. |
| [Depth Anything 3](https://github.com/ByteDance-Seed/Depth-Anything-3#model-zoo) | DA3 Small supports depth and camera pose at 0.08B parameters. The model table distinguishes it from the larger models with Gaussian prediction. | Pose estimation could help with a moving camera. A fixed single-frame mirror does not need it. |
| [SHARP](https://github.com/apple-aiml-research/ml-sharp) | Predicts 3D Gaussians from one image. The supplied trajectory renderer uses CUDA. The [model terms](https://github.com/apple-aiml-research/ml-sharp/blob/main/LICENSE_MODEL) restrict use to research and exclude product development. | Excluded from the application and its downloads. |
| [COLMAP](https://colmap.github.io/tutorial.html) | Structure from motion estimates camera poses from overlapping views. Multi-view stereo and fusion build denser geometry. | A fixed camera collecting successive frames of a moving hand lacks the viewpoint changes and static scene this approach needs. |
| [Original 3D Gaussian Splatting](https://repo-sam.inria.fr/fungraph/3d-gaussian-splatting/) and [gsplat](https://github.com/nerfstudio-project/gsplat) | The original method optimizes anisotropic Gaussians from calibrated views and composites them in visibility order. The [reference code](https://github.com/graphdeco-inria/gaussian-splatting/blob/main/LICENSE.md) has noncommercial terms. Apache-licensed gsplat provides [CUDA rasterization](https://docs.gsplat.studio/main/apis/rasterization.html) for PyTorch. | Use the projection and coverage ideas in a small CPU renderer. Ambient requires no training pass, CUDA toolkit, PyTorch or third-party rasterizer. |

## From one frame to a preview

1. **Acquire only the chosen view.** The existing camera worker supplies a clean mirrored RGB image at most 768 pixels on its long edge, with eye coordinates from the same exposure. Gaze uses the alignment crop. **Full frame** includes the surrounding camera image. Hands uses the current mirror or captured pose and its matching landmarks. A scene worker sees only the requested sample.
2. **Estimate relative depth.** [The estimator](../../ambient/desktop/depth.py) verifies the [pinned graph](../../ambient/assets.json) before loading it. It follows the [RGB normalization](https://huggingface.co/onnx-community/depth-anything-v2-small/blob/main/preprocessor_config.json), fits a 392-pixel long edge and rounds to multiples of the 14-pixel encoder patch. This is a deliberate CPU budget below the upstream default of 518. The worker uses [two intra-op threads with spinning disabled](https://onnxruntime.ai/docs/performance/tune-performance/threading.html). The 2nd and 98th percentiles become 0 (far) and 1 (near). Non-finite or effectively flat results yield a retry message.
3. **Lift the pixels.** When Splats first opens, sample up to 448 points along the long edge. Live and flat views skip geometry construction. With normalized nearness `n`, use `z = 1 / (0.82 + 0.40 n)`. With focal length `f` equal to the longer image dimension, [pinhole backprojection](https://www.open3d.org/docs/latest/python_api/open3d.geometry.PointCloud.html) gives `x = (u − cx) z / f` and `y = (v − cy) z / f`. Rotate the result about unit depth and project it through a perspective camera. This choice limits relief and preserves the front view. Neither focal length nor scene scale is measured.
4. **Handle boundaries.** At large depth jumps, compare local foreground and background colors to separate mixed pixels. Small rotations expose unseen areas. Inspired by [layered depth images](https://shihmengli.github.io/3D-Photo-Inpainting/), extend nearby visible background colors a short distance behind silhouettes. This adds at most one extra sample per input ray. These estimated fills cannot supply a focus target.
5. **Render Gaussian splats.** [The renderer](../../ambient/desktop/splats.py) keeps the nearest center in each projected pixel and spreads samples with a common circular screen-space Gaussian. Equal kernel sizes let it convolve weighted RGB, total weight and coverage as images. The normalized color is `G ∗ (w RGB) / (G ∗ w)` with `w = exp(−26 (z − 1))` using view-space depth. Near surfaces dominate overlapping tails, a related idea to [softmax splatting](https://sniklaus.com/softsplat). Opacity comes from coverage. A final 3 × 3 filter softens stair steps at occluding edges in the camera view. The result is a point-based preview with fixed source colors. It has no learned radiance field, view-dependent lighting or optimized 3D covariance.
6. **Inspect.** A click selects an estimated depth band. Color mode also blurs other layers. Orbiting, zooming and changing focus reuse the cached reconstruction. Camera orbit is limited to ±19° horizontally and ±14° vertically. [The desk](../../ambient/desktop/desk_scene.py) uses the same renderer with procedural surfaces. Its depth colors reflect view-space distances in that diagram. Gaze and check overlays project through the display corners with perspective correction.

## Measurements

Local Linux run on a Ryzen 5 5600X, Python 3.12, ONNX Runtime 1.32.0 CPU and OpenCV 5.1.0. The benchmark warms each operation, then reports **median / p95 in milliseconds** over 30 trials. Input sizes are height × width. Orbit renders use 960 × 540 pixels.

| Input | Model input | Estimate | Build layers | Render orbit | Splats |
| --- | --- | --- | --- | --- | ---: |
| Portrait | 392 × 308 | 225.9 / 235.4 | 32.0 / 38.0 | 12.6 / 18.8 | 202,659 |
| Thumb | 392 × 364 | 278.7 / 291.3 | 26.1 / 26.4 | 12.0 / 13.7 | 185,329 |
| Cats and dogs | 196 × 392 | 141.1 / 146.6 | 19.4 / 20.8 | 13.2 / 18.8 | 131,531 |
| Three displays | — | — | — | 19.9 / 24.3 | 192,122 |

Verification and session load took 166 ms. Peak resident memory for the entire benchmark process was 397 MiB. The timings exclude camera capture, process startup, interprocess copies and Qt painting. The [fixture trial](../../bench/depth.py) checks that a patch on each subject scores nearer than a background corner. It does not measure physical accuracy.

In a separate virtual X11/i3 session the real capture loop read repeated [public test images](../../bench/assets.json) through a simulated camera. Six Live updates on the portrait took about 2.9 seconds while gaze tracking reported 20 fps. The exercise covered eye and palm anchors, pausing, inspecting a frozen hand, switching views and stopping during inference. A physical webcam and sustained load on a lower-power laptop still need testing.

## Limits and next checks

Depth ordering can fail on reflective surfaces, thin fingers, textureless backgrounds or unfamiliar scenes. Per-frame normalization can change the colors even when an object stays still. A copied background may stretch or leave gaps near occlusions. Test those cases with the [alpha checklist](../alpha-testing.md#try-the-scene-previews). Physical monitor angles, camera extrinsics and absolute distances cannot be recovered from this preview. Ambient keeps existing gaze calibration, targeting and hand recognition independent of depth estimates.
