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

Voice test → transcript, command and reply preview
Command response or fixed cue → speech worker → WAV to local player
```

- [The native app](../ambient/desktop/app.py) owns the UI and private local control socket. [The bridge](../ambient/desktop/bridge.py) coordinates capture, profiles, overlays and permission changes. QML describes the workspace, controls and full-screen targets.
- [Devices](../ambient/desktop/devices.py) starts and reaps [workers](../ambient/desktop/workers.py) as needed. A single process opens the camera and shares a frame between face and hand detection. It loads or unloads the hand reader in place, and the UI ignores outdated acknowledgements while the level changes. A separate process owns the microphone. The model downloader and input scanner have short-lived workers. No model runs just to show the workspace.
- [Preferences](../ambient/desktop/preferences.py) separates editable TOML from private fitted maps. Changing the camera, resolution, framing or display geometry selects a different map. Changing the physical angle without changing these identifiers still calls for recalibration.
- [The session](../ambient/desktop/session.py) owns live consent, gaze history, timing and the proposed target. The [router](../ambient/core.py) and [exact phrase parser](../ambient/intent.py) resolve actions. The [actuator](../ambient/desktop/actuation.py) accepts only the supported desktop operations.
- [The dock](../ambient/ui/Dock.qml) releases the main tile without taking keyboard focus. Dragging across displays stores coordinates relative to the selected monitor. Expansion keeps the dock in bounds. Transitions cancel requests and invalidate old gaze. [The feedback bar](../ambient/ui/FeedbackBar.qml) is click-through. It can show relative steps during a melody and the time left to confirm.
- [Workspace](../ambient/ui/Workspace.qml) shows the display layout and next setup step in Preview. Live Control and an explicit rehearsal in [Calibration → Actions](../ambient/ui/ActionCalibration.qml) share the [command buttons](../ambient/ui/CommandPanel.qml). The footer owns continuous microphone modes.
- [Calibration](../ambient/ui/Calibration.qml) separates practice from live commands. A voice test starts a dedicated worker with no whistle mappings, arms once and compares its transcript to the active vocabulary without routing it. Hand preview disables requests. The keyboard check listens locally with inputs stopped.
- [Gesture handling](../ambient/desktop/hands.py) displays mirrored hand joints from the full camera frame. It saves the median of seven stable [pose signatures](../ambient/gestures.py) as distances normalized by palm length. Near ties abstain. Open palm takes precedence. A release and timed hold separate successive commands.
- [Playback](../ambient/desktop/playback.py) streams local PCM through a player process. [Synthesis](../ambient/desktop/synthesis.py) takes one phrase at a time over a pipe and sends text to eSpeak NG on stdin. A command mic discards input during playback and a 240 ms tail. Recognition resumes with fresh history. Playback never starts a mic.

## Estimating gaze

The [eye measurements](../ambient/desktop/eyes.py) combine head pose with both irises measured relative to their own eye corners, face position, apparent eye separation, roll, lid positions, aperture and a contrast-weighted center from each eye patch. No face, multiple detected faces, closed eyes or insufficient detail interrupt tracking.

[Calibration](../ambient/desktop/tracking.py) waits for the target to settle before collecting a continuous hold. Quick uses a median over at least six observations and 425 ms. Detailed requires ten or more observations spanning at least 900 ms. It checks within-hold spread and drift between the first and last thirds. Camera gaps, invalid frames and blinks restart the hold.

Detailed adds a per-display reference pose at the center. A guided turn, chin movement or tilt must reach 3.5–14 degrees on the requested axis relative to that reference. Holding the same target during different poses gives the fit examples of eye movements that compensate for head movement. The guide also asks for movements between neighboring dots. A turn of at least 3.5 degrees between paired holds causes both dots to repeat.

The [map](../ambient/desktop/mapping.py) compares regularized fits using head pose, eye offsets, both, additional position and appearance signals or a curved response. Detailed uses the medians of three consecutive parts of each hold. Each hold has equal weight regardless of frame rate. Cross-validation holds out a whole fixation at a time, including both targets together for a pair. A detailed fit must beat the mean error of always guessing the display center on at least one screen. This guards against learning only the head exercises. Model selection considers the median and high-end error as well as how closely the predicted shifts match the movements between neighbors.

Five separate single targets measure display hits, median and high-end radial error, axis errors and frame jitter. Four new close pairs independently check relative movement and absolute landing accuracy on detailed maps. Only single-target checks determine the grade. Neither set influences model selection. Recenter estimates a small common translation, then repeats the checks. Existing maps without pair counts still load and retain their five checks.

Live tracking rejects stale and out-of-range observations. A three-frame median and a time-based adaptive filter damp small movements and respond faster to a deliberate shift. A large jump immediately prevents action. Two consistent frames establish a new target. Fluctuations at a shared edge can keep the previous ring visible in amber while the target is unavailable. Dwell checks include raw scatter so smoothing cannot hide erratic input. An uncertainty rectangle overlapping a second display blocks action. A point inside a display can reach its last pixel when no other display overlaps the uncertainty region.

Window operations have additional checks. i3 matching converts it into physical output coordinates, respects visible tabs and floating windows and requires one unambiguous target. The precision lens enlarges a frozen crop, maps gaze back into original coordinates and shrinks the projected uncertainty by the same scale.

[Pointing practice](../ambient/desktop/practice.py) uses fresh observations and the same lens geometry on a generated grid. Entering practice clears Control, stops the mic and cancels pending commands. The bridge routes shortcuts to the grid until exit. Changing views clears the previous fixation. Each method tests two adjacent cells on each of two fixed grids, then two more locations, with a separate count of pairs where both cells were hit. Only aggregate results from two completed rounds per display remain in memory for comparison. See [the practice instructions](live-validation.md#practice-without-moving-the-pointer).

## Intent and consent

- Both sensors start off. Starting the camera enables Preview. Control is explicit and session-local. Looking alone never clicks, focuses or types.
- The microphone sends a level meter while active. [Whistles](whistles.md) can run by themselves or alongside voice. [Practice](../ambient/desktop/whistles.py) has a dedicated input path without commands or voice models. The practice worker and UI each enforce a one-minute limit.
- Live whistles check the profile, input mode and event age. Glides, bends and melodies can trigger actions or confirm ordinary proposals. A confirmation must arrive after the proposal. The session resets partial microphone input and held gestures when prompting. A melody matches a complete sequence of relative steps after a pause. The target for a direct command comes from that moment. Actions use the existing proposal path. Cancel, mic off, Preview and Stop all can interrupt an active request. Opening the lens, arming speech and stopping inputs are local controls. [Detector design and measurements](research/whistles.md) cover accidental triggers.
- A one-command mic owns the input from startup to the first result, timeout or cancellation. Arming waits for worker readiness. The mic closes before a pending confirmation. The continuous voice path reuses its worker across requests.
- Command speech detection and decoding run only after arming. Device samples become 32 ms mono blocks at 16 kHz. Block times account for the unread device queue, resampler delay and buffered samples. The worker discards idle audio before it signals readiness. Silero finds speech boundaries and Moonshine Base int8 recognizes one bounded English utterance.
- The target is taken from the latest fresh observation at or before detected speech onset. A newer loss supersedes earlier gaze. Commands requiring a window bind to its i3 container, X client and geometry. A matching application class can override individual phrases in the active profile. The live resolver uses the class at onset and checks the window again before acting. The editor and voice test use an explicit selector. Confirmation needs fresh compatible gaze. Window-specific execution rechecks the original target.
- Confirmation practice in **Calibration → Actions** exercises real deadlines, gaze matching and hand checks in Preview. Confirmation resolves to a Preview result. It cannot reach the actuator or present dictated text. Changing to Control clears pending requests and gaze history.
- Installed and user-supplied phrases share one profile-specific vocabulary. A phrase can bind to an existing action and provide a success response, or it can reply directly without calling the actuator. Responses never interpolate a transcript or window title. The reserved typing prefix cannot be remapped.
- Speech and direct whistled actions default to confirmation. Whistle-armed speech and hand-triggered desktop actions always require it. A configured pose or separate whistle can confirm ordinary actions. Typing and closing are separately locked and require an explicit key or button. Typing uses targeted X events to the focused client. Scrolling verifies the X window under the pointer and restores pointer position.
- Frames, alignment thumbnails, lens pixels, audio and transcripts stay in process memory. The desktop never writes a sensor log. Model downloads are explicit and checked against the [runtime manifest](../ambient/assets.json). Other programs running as the same local user can send the documented [control commands](configuration.md#keyboard-and-i3).

## Research boundary

The wheel contains the desktop, its shared routing and configuration code and its UI assets. [The lab](../bench/README.md) stays in the source distribution. It owns ZeroMQ replay, evaluation, synthetic examples, alternative models, agent simulations and the yaw-only classifier trials. No replay plan can be passed to the live actuator through the CLI. The [original proposal](research/original-design.md) preserves earlier design alternatives.
