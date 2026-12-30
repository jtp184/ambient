# Depth and scene reconstruction in Ambient 0.4

**Decision.** Estimate relative depth from the full, mirrored camera image with Depth Anything V2 Small. Render observed surfaces as Gaussian splats. Workspace, Gaze and Hands use the same projection and visibility checks. The 2D display map still uses monitor coordinates supplied by the desktop. A camera facing the user usually cannot see those monitors.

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

1. **Pair one exposure with its detections.** The existing [camera worker](../../ambient/desktop/workers.py) mirrors a clean RGB frame at up to 768 pixels on its long edge. It adds the gaze crop origin to each detected eye center before mirroring and normalizing by the full dimensions. The hand wire already uses mirrored coordinates in units of image height. Dividing its horizontal coordinates by the sensor aspect ratio gives the same coordinate system. The Hands preview pairs the displayed image with its current or frozen rig.

2. **Estimate relative depth.** [The estimator](../../ambient/desktop/depth.py) verifies the [pinned graph](../../ambient/assets.json) before loading it. It follows the [RGB normalization](https://huggingface.co/onnx-community/depth-anything-v2-small/blob/main/preprocessor_config.json), fits a 392-pixel long edge and rounds to multiples of the 14-pixel encoder patch. This is a deliberate CPU budget below the upstream default of 518. The worker uses [two intra-op threads with spinning disabled](https://onnxruntime.ai/docs/performance/tune-performance/threading.html). The 2nd and 98th percentiles become 0 (far) and 1 (near). Non-finite or effectively flat results yield a retry message.
3. **Lift observed pixels.** Splats samples up to 448 points on the long edge. Flat views can defer this work. With normalized nearness `n`, use `z = 1 / (0.82 + 0.40 n)`. For focal length `f` equal to the longer image dimension, [pinhole backprojection](https://www.open3d.org/docs/latest/python_api/open3d.geometry.PointCloud.html) gives `x = (u − cx) z / f` and `y = (v − cy) z / f`. Rotate about unit depth and project through a perspective camera. The projected bounds of the camera frustum determine the fit, so moving a subject leaves the framing stable. The focal length and scale are assumptions.
4. **Separate edges and add relief.** At a large depth jump, compare colors on each side before assigning a sample to the nearer or farther surface. A bilateral filter isolates smaller depth variations within surfaces. Strengthen those variations by at most 0.035 in normalized nearness, keeping the sampled depth for focus. Use their slopes for subtle directional shading during an orbit. Remove foreground fringes on the receding side of silhouettes. Front view retains the camera colors.
5. **Render Gaussian splats.** [The renderer](../../ambient/desktop/splats.py) gives each Gaussian a radius of `0.57 z / f` in camera units. Its projected radius varies with the view, with a screen-space floor to cover rounding gaps. Keep the nearest center in each pixel and group similar radii for separable Gaussian convolution. Accumulate weighted color and total weight across groups, then divide. The depth weight `exp(−26 (z_view − 1))` favors near surfaces in overlapping tails, an idea related to [softmax splatting](https://sniklaus.com/softsplat). Coverage determines opacity separately. The main cloud still contains one sample per observed ray.
6. **Fill small gaps.** Project a second, coarser layer from a local average biased toward far samples. Composite it behind uncovered splats within the projected camera perimeter. This soft fill approximates hidden colors. It never supplies a pick, marker or measured depth.
7. **Project the markers.** Each pair of eye centers and each hand’s 21 joints uses the same exposure and projected cloud. The depth buffer hides joints behind other surfaces. A visible fingertip can remain on screen even if its palm is outside the view. Future detectors can pass normalized camera coordinates to `Reconstruction.locate` to test visibility and read relative depth.
8. **Inspect.** The scene opens at −7° yaw and 3° pitch. Orbit is limited to ±19° horizontally and ±14° vertically. Clicking selects an estimated depth band on the displayed frame and pauses live updates. The worker can redraw it while computing a replacement. Only the displayed frame and its replacement need to coexist. Color mode also blurs other layers.

## Measurements

Local Linux run on a Ryzen 5 5600X, Python 3.12, ONNX Runtime 1.32.0 CPU and OpenCV 5.1.0. The benchmark warms each operation, then reports **median / p95 in milliseconds** over 30 trials. Input sizes are height × width. Orbit renders use 960 × 540 pixels.

| Input | Model input | Estimate | Build cloud | Render orbit | Splats |
| --- | --- | --- | --- | --- | ---: |
| Portrait | 392 × 308 | 222.6 / 227.3 | 49.2 / 61.4 | 21.8 / 26.0 | 160,832 |
| Thumb | 392 × 364 | 272.6 / 277.9 | 41.5 / 41.9 | 24.3 / 24.7 | 155,092 |
| Cats and dogs | 196 × 392 | 138.7 / 140.9 | 28.0 / 28.2 | 24.6 / 27.4 | 100,352 |

Verification and model load took 167 ms. Peak resident memory for the benchmark process was 418.9 MiB. Timings exclude camera capture, process startup, interprocess copies and Qt painting. The [fixture trial](../../bench/depth.py) compared each subject against a background corner. The portrait scored 0.62 versus 0.05, the thumb 0.85 versus 0.21 and the dog 0.98 versus 0.02. These checks test ordering within each image.

In a virtual X11/i3 session the capture loop read repeated [public test images](../../bench/assets.json) through a simulated camera. Six live updates on the portrait took 2.73 seconds while gaze tracking reported 20 fps. The exercise covered the Workspace toggle, eye and hand alignment, pausing, a frozen pose, switching views and stopping during inference.

### Live orbit regression

The previous build could freeze when the panel requested an exposure, started rendering a drag, then tried to send RGB while the renderer was sending RGBA back. Both messages could exceed the pipe buffer. A trace of the stalled GUI showed the blocking send. The [controller](../../ambient/desktop/scene_controls.py) now reserves the idle pipe until the exposure has transferred. It keeps only the latest requested pose during that interval and resumes orbit rendering during estimation. [Tests](../../tests/test_scene.py) interleave fresh frames, drag changes and pause.

Live requests are spaced at least 330 ms apart. While dragging, changes coalesce over 32 ms and renders fit within 720 × 480, returning to at most 1120 × 760 on release. A virtual X11 test sent 3,000 mouse moves with 10 ms event waits and repeated refreshes. It reached frame 747 in 34.27 seconds and returned cleanly to the display map. Loop intervals including the waits were 12.7 ms at the 95th percentile, 26.8 ms maximum. These intervals measure responsiveness to input.

We repeated the test with Qt’s threaded OpenGL renderer using Mesa llvmpipe. The Workspace scene completed 1,650 mouse moves in 18.41 seconds and reached frame 414. The live Hands view completed 6,000 moves in 76.08 seconds and reached frame 1,623. Both restored a full-size final view and closed cleanly. These virtual sessions used CPU rendering throughout. GPU drivers, a physical webcam and sustained load on a lower-power laptop still need testing.

## Limits and next checks

Depth ordering can fail on reflective surfaces, thin fingers, textureless backgrounds or unfamiliar scenes. Per-frame normalization can change the colors even when an object stays still. The camera cannot supply information behind an occluder. Large rotations make the gaps easier to see. Test those cases with the [alpha checklist](../alpha-testing.md#try-the-scene-previews). Physical monitor angles, camera extrinsics and absolute distances cannot be recovered from this preview. The optional scene estimator stays separate from the inexpensive face and palm depth comparisons in [tracking](../design.md#estimating-gaze).
