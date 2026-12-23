# How Ambient works

Ambient is a camera-first, local desktop application for Linux. The i3 desk with two portrait displays and an ultrawide center is the reference layout. The same calibration and control paths handle a single laptop display. Webcam pointing depends on the individual setup. The app measures error on each display before enabling any action there.

See the [interaction design review](research/interaction-design.md) for how Ambient communicates readiness, intent and consent, and how to test that understanding at a desk.

## A session

```text
V4L2 camera → face, eyes, optional hands ───┐
                                         ├→ Qt session → Preview or confirmed action
Microphone → arm → VAD → English speech ──┤                    ↓
           ↳ glides, bends or melodies ────┤                    ↓
Keyboard or local shortcut socket ────────┘             X11 / i3 / playerctl

Microphone → Notes only → English speech → editable draft
Draft selection or fixed reply → speech worker → WAV to local player
```

- [The native app](../ambient/desktop/app.py) owns the UI and private local control socket. [The bridge](../ambient/desktop/bridge.py) coordinates capture, profiles, overlays and permission changes. QML describes the workspace, controls and full-screen targets.
- [Devices](../ambient/desktop/devices.py) starts and reaps [workers](../ambient/desktop/workers.py) as needed. A single process opens the camera and shares a frame between face and hand detection. It loads or unloads the hand reader in place, and the UI ignores outdated acknowledgements while the level changes. A separate process owns the microphone. The model downloader and input scanner have short-lived workers. No model runs just to show the workspace.
- [Preferences](../ambient/desktop/preferences.py) separates editable TOML from private fitted maps. Changing the camera, resolution, framing or display geometry selects a different map. Changing the physical angle without changing these identifiers still calls for recalibration.
- [The session](../ambient/desktop/session.py) owns live consent, gaze history, timing and the proposed target. The [router](../ambient/core.py) and [exact phrase parser](../ambient/intent.py) resolve actions. The [actuator](../ambient/desktop/actuation.py) accepts only the supported desktop operations.
- [The dock](../ambient/ui/Dock.qml) releases the main tile without taking keyboard focus. Transitions cancel requests and invalidate old gaze. [The feedback bar](../ambient/ui/FeedbackBar.qml) is click-through. It can show relative steps during a melody and the time left to confirm.
- [Notes](../ambient/desktop/notes.py) owns a separate, time-limited [dictation path](../ambient/desktop/dictation.py). One decoder runs off the capture thread. The queue holds up to three phrases and closes capture before draining the last results. Only the visible editor takes transcripts. Draft text is absent from settings, status and automatic replies.
- [Playback](../ambient/desktop/playback.py) streams local PCM through a player process. [Synthesis](../ambient/desktop/synthesis.py) takes one phrase at a time over a pipe and sends text to eSpeak NG on stdin. A command mic discards input during playback and a 240 ms tail. Recognition resumes with fresh history. Playback never starts a mic.

## Estimating gaze

The [eye measurements](../ambient/desktop/eyes.py) combine head pose with both irises measured relative to their own eye corners, face position, apparent eye separation, roll, lid positions, aperture and a contrast-weighted center from each eye patch. No face, multiple detected faces, closed eyes or insufficient detail interrupt tracking.

[Calibration](../ambient/desktop/tracking.py) uses the median of a stable hold for each target. The [map](../ambient/desktop/mapping.py) compares regularized fits by leaving out a whole fixation at a time. The model can use head pose, eye offsets, both, additional position and appearance signals or a curved response when enough targets are available. A separate check measures display hits, median and high-end radial error, axis errors and frame jitter. It does not select training points. Recenter estimates a small common translation, then repeats the checks.

Live tracking rejects stale and out-of-range observations. Smoothing restarts after a large jump or display change. Dwell and observed jitter constrain when a target becomes usable. The point carries an uncertainty rectangle measured in logical pixels. i3 matching converts it into physical output coordinates, respects visible tabs and floating windows and requires one unambiguous target. The precision lens enlarges a frozen crop, maps gaze back into original coordinates and shrinks the projected uncertainty by the same scale.

[Pointing practice](../ambient/desktop/practice.py) uses fresh observations and the same lens geometry on a generated grid. Entering practice clears Control, stops the mic and cancels pending commands. The bridge routes shortcuts to the grid until exit. Changing views clears the previous fixation. Only aggregate results from two completed rounds per display remain in memory for comparison. See [the practice instructions](live-validation.md#practice-without-moving-the-pointer).

## Intent and consent

- Both sensors start off. Starting the camera enables Preview. Control is explicit and session-local. Looking alone never clicks, focuses or types.
- The microphone sends a level meter while active. [Whistles](whistles.md) can run by themselves or alongside voice. [Practice](../ambient/desktop/whistles.py) has a dedicated input path without commands or voice models. The practice worker and UI each enforce a one-minute limit.
- Live whistles check the profile, input mode and event age. A glide can arm speech or cancel. A melody matches a complete sequence of relative steps after a pause. The target for a direct command comes from that moment. Actions use the existing proposal path. Cancel, mic off, Preview and Stop all can interrupt an active request. Opening the lens, arming speech and stopping inputs are local controls. [Detector design and measurements](research/whistles.md) cover accidental triggers.
- A one-command mic owns the input from startup to the first result, timeout or cancellation. Arming waits for worker readiness. The mic closes before a pending confirmation. The continuous voice path reuses its worker across requests.
- Command speech detection and decoding run only after arming. Device samples become 32 ms mono blocks at 16 kHz. Block times account for the unread device queue, resampler delay and buffered samples. The worker discards idle audio before it signals readiness. Silero finds speech boundaries and Moonshine Base int8 recognizes one bounded English utterance.
- The target is taken from the latest fresh observation at or before detected speech onset. A newer loss supersedes earlier gaze. Commands requiring a window bind to its i3 container, X client and geometry. Confirmation needs fresh compatible gaze. Window-specific execution rechecks the original target.
- Optional confirmation practice exercises real deadlines, gaze matching and hand checks in Preview. Confirmation resolves to a Preview result. It cannot reach the actuator or present dictated text. Changing to Control clears pending requests and gaze history.
- Speech defaults to confirmation. Every whistle-originated desktop action in Control asks for confirmation, including speech armed by whistle. Optional gesture confirmation needs a neutral release and one held thumb. Typing and closing are separately locked and always require an explicit key or button. Typing uses targeted X events to the focused client. Scrolling verifies the X window under the pointer and restores pointer position.
- Frames, alignment thumbnails, lens pixels, audio and transcripts stay in process memory. The desktop never writes a sensor log. Model downloads are explicit and checked against the [runtime manifest](../ambient/assets.json). Other programs running as the same local user can send the documented [control commands](configuration.md#keyboard-and-i3).

## Research boundary

The wheel contains the desktop, its shared routing and configuration code and its UI assets. [The lab](../bench/README.md) stays in the source distribution. It owns ZeroMQ replay, evaluation, synthetic examples, alternative models, agent simulations and the yaw-only classifier trials. No replay plan can be passed to the live actuator through the CLI. The [original proposal](research/original-design.md) preserves earlier design alternatives.
