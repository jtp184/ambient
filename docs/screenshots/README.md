# Ambient screenshots

These are captures of the desktop app running on a private virtual X11 display or the Qt offscreen platform. The setup, sensor activity, gaze points and calibration errors are examples. See [measured results](../research/benchmarks.md) for the experiments.

## Workspace

The [welcome tour](welcome.png) introduces Preview and explains what to try first. Replay it in Setup.

![First of four setup steps](welcome.png)

[Workspace](workspace.png) starts with both inputs off. The display map mirrors the position and orientation of the monitors.

![Workspace before camera start](workspace.png)

[Preview](tracking.png) shows where Ambient thinks you’re looking. The center display is highlighted and the marker shows the settled target. Compare the [narrow view](tracking-small.png) and [ultrawide view](ultrawide.png). The Calibration button opens gaze setup and practice.

![Workspace tracking the center monitor in Preview](tracking.png)

[Setup](setup.png) guides you through the next available step and optional inputs.

## Calibration and control

The [detailed gaze pass](../live-validation.md) uses [color and shape](reticles.png) to tell you when to adjust, hold still or bring your eyes back into view. Keep looking at the center as you turn or tilt. If the [shoulder tilt](head-turn.png) stays amber when you’re in position, press **Enter** to accept the angle and hold still as the ring closes. For [nearby dots](close-pair.png), move just your eyes and follow the filled one.

[Accuracy review](calibration.png) compares the gaze estimates with five check targets per display. Here the portrait displays qualify for window actions and the center display qualifies for direct pointing. **Shifts** and **Both dots** show how well the map distinguished four fresh pairs on each display.

![Calibration check plot and results by display](calibration.png)

[Check again](recheck.png) puts fresh scores above saved ones and flags a drop in grade.

[Practice pointing](practice.png) compares direct pointing with the lens on 24 and 44 px targets. In this example one direct point hit a neighboring square.

[Calibration → Actions](actions.png) lets you aim, confirm or cancel in Preview. Leaving the tab ends practice.

[Desktop control](consent.png) asks for permission for this session and explains how to stop. [Workspace in Control](live.png) includes the live action buttons.

![Session control permission dialog](consent.png)

## Calibrate inputs

[Voice calibration](test-voice.png) compares your example with the transcript, matched action and reply. [Keyboard calibration](test-keys.png) checks a shortcut without running it.

[Whistle calibration](../whistles.md#calibrate-your-whistles) starts with your low and high notes. Then whistle two groups of three to measure your natural pause. Match each [highlighted shape](whistle-check.png) before you [review the changes](whistle-review.png).

| An exact voice match | A pause between groups |
| --- | --- |
| ![Voice test for Take five](test-voice.png) | ![Three notes detected, waiting for the second group](test-whistle.png) |

[Hand calibration](hand-idle.png) shows the five fingertips of each hand before you turn on the camera. **Preview hands** shows the measured joints. The example below uses a test image and its reflection. “Double lift” is a custom two-hand pose. You can assign it an action in [Commands → Hands](gestures.png).

![Left and right hand landmarks with a custom gesture detected](hands.png)

## Commands and settings

[Commands → Voice](voice.png) keeps the phrase list next to the editor. Filter by action, source or status and switch all matches on or off together. [Nicknames](nicknames.png) lists the names Ambient found on your displays and i3 workspaces.

![The phrase library and the grouped action menu for Pause](voice.png)

The [phrase editor](shortcuts.png) pairs “Save draft” with **Ctrl+Shift+S**. Other options include launching an application or running a saved shell or Python snippet. The [Firefox example](apps.png) disables “Take five” only in that application.

![Recording a keyboard shortcut for a personal phrase](shortcuts.png)

[Tracking settings](settings.png) control the gaze marker, hold time, smoothing and attention level. [Safety](safety.png) collects confirmation settings, timeouts and permissions.

![Marker, hold time, smoothing and attention settings](settings.png)

## Whistle shortcuts

[Whistles](../whistles.md) lets you practice without desktop actions. The six-note collection pairs a contour and a text description with each action. The example below shows the editor before assignment.

![The six-note precision lens melody and suggested shortcuts](whistles.png)

## Away from the panel

[Quiet background](appearance.png) hides the idle ring and routine notices outside Ambient. The [floating dock](../configuration.md#background-controls) stays reachable when the i3 tile is hidden. The passive melody guide shows the closing pause for a six-note lens shortcut.

| Expanded dock | Waiting for the last pause |
| --- | --- |
| ![Camera and mic on, with separate controls for mic off, Preview and Stop all](dock.png) | ![Detected contour, precision lens and pause indicator](melody-guide.png) |

## Spoken replies

[Speech settings](../configuration.md#spoken-replies) offer system and neural voices, a sample, speaker selection, speed, volume and optional replies.

![Neural speaker 21 with spoken replies off](speech.png)
