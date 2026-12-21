# Research: Visual Input

Status: desk research, December 2026. Most speed figures found online are from vendors or are browser/mobile numbers. **Every number here is directional until we run it on our own hardware** (see the Roadmap, M0).

Target hardware: a Ryzen 5 5600X (6c/12t, AVX2, no AVX-512) with 62 GB RAM. The GPU is an RX 580 (Polaris), which current ROCm doesn't support, so in practice everything runs on the CPU. The camera is a 2K USB webcam with a mic, not yet connected. The secondary target is a laptop webcam.

Monitor layout (from xrandr): a portrait 1080×1920 screen on the left, a 3440×1440 ultrawide in the center, and a portrait 1080×1920 screen on the right. The monitors are spread out horizontally, which makes "which monitor" the easiest gaze case to separate.

## Gaze / line of sight

The approaches below build on each other:

| Layer | Tool | What it gives | CPU cost (expected) |
|---|---|---|---|
| Face mesh + head pose | MediaPipe Face Landmarker (Tasks API) | 478 landmarks, iris points, blendshapes, and a facial transformation matrix (head pose) | Low: real-time on a single core at 640×480 |
| Appearance-based gaze | L2CS-Net (ResNet50 ONNX ~91 MB, or MobileOne S0 ~5 MB) | Gaze yaw/pitch angles from a face crop | ResNet50 is heavy; MobileOne is the CPU candidate |
| Personalized screen mapping | EyeTrax (Python), WebEyeTrack/BlazeGaze (670 KB CNN, few-shot) | Calibrated screen x/y | Low; needs a calibration routine |
| Hardware IR tracker | Tobii, etc. | Precise gaze | Ruled out: no hardware, weak Linux support |

**Assessment**
- **Which monitor:** very achievable. Head yaw from MediaPipe's transformation matrix plus a 3-zone classifier, with hysteresis, should be enough given the layout above.
- **Which window/region:** plausible with head pose + iris offset + per-session calibration (9–16 point). Published webcam systems report errors of roughly 2–4° after calibration, which at desk distance is a few centimeters on screen. That is region-level, not word-level.
- **Line/word:** not realistic with a webcam. Treat it as a stretch research goal only.
- Calibration has to be redone whenever the setup changes (Gudi et al. 2020). This conflicts with the "fiddly setup" anti-goal, so the design should use *implicit* recalibration: every time you click or type, Ambient learns where you were looking.

## Pose and gesture

- **MediaPipe Gesture Recognizer / Hand Landmarker:** 21 hand landmarks, world coordinates, handedness, and 7 built-in gestures. Custom gestures can be trained with Model Maker or classified from landmarks with a small classifier. It runs on the CPU by default, and the GPU is opt-in.
- **MediaPipe Pose Landmarker:** 33 body points, for presence, standing vs sitting, and facing direction.
- Bench use: hands may be holding tools or wearing gloves, so hand-landmark reliability drops. Prefer **coarse, robust gestures** (open palm hold, point, thumbs) and treat whistles/wake words as the main triggers at the bench.

## Concentration / attention estimation

- Research (DeepFace-Attention / MATT, 2024; OpenMATB pose study, 2026) uses blink rate, head pose, facial action units, and gaze dispersion. A lower blink rate correlates with higher attention.
- Accuracy across different people is poor (43% vs 33% chance in the 2026 study), but **for a single user** a personally tuned estimator is reasonable.
- There is no ready-made open-source library, so we build it from MediaPipe blendshapes (`eyeBlinkLeft/Right`), head pose stability, and input-device activity.
- Recommendation: start with a simple heuristic score (typing cadence + gaze stability + blink rate) and expose it as an event. Don't claim it's accurate.

## 3D environment reconstruction

- **Monocular depth:** Depth Anything V2 Small (Apache-2.0; the larger variants are non-commercial) and V3 Small have ONNX exports. One reported int8 V3 Small timing is ~100 ms per frame on unspecified hardware.
- Ambient doesn't need a live 3D map. It needs a **one-time scene model**: where the monitors, bench, and camera sit relative to each other. So the plan is to run depth plus a guided calibration (look at each monitor corner, look at the bench) once during setup and store the result as a small scene file. Continuous reconstruction is out of scope.

## Code scanning (QR / barcodes / part codes)

- **zxing-cpp (Python bindings)** beat pyzbar on real-world QR (74% vs 39% in a vendor benchmark) and handles DataMatrix, which is common on parts and packages. Decodes take roughly 15–30 ms per image.
- Custom behavior: an **"Ambient code" namespace**, i.e. QR payloads like `ambient://scene/soldering` that switch context or trigger an action. Payloads that don't match go through a configurable router (part number lookup, URL, clipboard).
- Webcam motion blur and focus are the real risks. The 2K camera helps, so decode on a full-resolution crop and don't scan every frame. Scanning should be an attention level you turn on, not something that's always running.

## Object recognition

- Open-vocabulary detectors exist: YOLO-World (ONNX ports exist), YOLOE / YOLOE-26 (2026), and OV-DEIM (2026). None have published CPU fps numbers we could find.
- Use: "what am I holding" on demand, not continuously. Run it at the highest attention level only, on a single frame.
- A cheaper path to evaluate: a closed-set YOLO26n for common bench objects, with the open-vocab model only on demand.

## Sources
- [EyeTrax](https://pypi.org/project/eyetrax/0.2.4/)
- [gaze_track_webcam](https://github.com/ChiShengChen/gaze_track_webcam)
- [WebEyeTrack / BlazeGaze](https://arxiv.org/html/2508.19544v1)
- [EyeTheia (2026)](https://arxiv.org/html/2601.06279)
- [Gudi et al. 2020, camera-to-screen calibration](https://arxiv.org/abs/2009.01270v1)
- [L2CS-Net](https://github.com/Ahmednull/L2CS-Net)
- [gaze-estimation ONNX exports (MobileOne)](https://yakhyo.github.io/gaze-estimation)
- [MediaPipe gesture recognizer (Python)](https://ai.google.dev/edge/mediapipe/solutions/vision/gesture_recognizer/python)
- [MediaPipe hand landmarker (Python)](https://developers.google.com/edge/mediapipe/solutions/vision/hand_landmarker/python)
- [DeepFace-Attention](https://arxiv.org/abs/2408.05523v1)
- [OpenMATB pose attention study (2026)](https://arxiv.org/html/2603.17767)
- [Depth Anything V2 Small ONNX](https://huggingface.co/onnx-community/depth-anything-v2-small)
- [Depth Anything V3 Small ONNX](https://huggingface.co/en970/depth-anything-v3-small-onnx)
- [zxing-cpp vs pyzbar benchmark (Dynamsoft)](https://www.dynamsoft.com/codepool/python-zxing-zbar-barcode.html)
- [QR benchmark, 536 images (Dynamsoft)](https://www.dynamsoft.com/codepool/qr-code-reading-benchmark-and-comparison.html)
- [zxing-cpp](https://github.com/zxing-cpp/zxing-cpp/)
- [YOLOE-26](https://arxiv.org/html/2602.00168)
- [OV-DEIM](https://arxiv.org/html/2603.07022)
- [ONNX YOLO-World](https://github.com/ibaiGorordo/ONNX-YOLO-World-Open-Vocabulary-Object-Detection)
