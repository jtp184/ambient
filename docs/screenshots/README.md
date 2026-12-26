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

The [detailed pass](../live-validation.md) includes [guided head movements](head-turn.png) and [nearby dots](close-pair.png). Keep looking at the center during head movements. For pairs, keep your head still and follow the filled dot.

[Accuracy review](calibration.png) compares the gaze estimates with five check targets per display. Here the portrait displays qualify for window actions and the center display qualifies for direct pointing. **Shifts** and **Both dots** show how well the map distinguished four fresh pairs on each display.

![Calibration check plot and results by display](calibration.png)

[Check again](recheck.png) puts fresh scores above saved ones and flags a drop in grade.

[Practice pointing](practice.png) compares direct pointing with the lens on 24 and 44 px targets. In this example one direct point hit a neighboring square.

[Calibration → Actions](actions.png) lets you aim, confirm or cancel in Preview. Leaving the tab ends practice.

[Desktop control](consent.png) asks for permission for this session and explains how to stop. [Workspace in Control](live.png) includes the live action buttons.

![Session control permission dialog](consent.png)

## Test inputs

[Voice calibration](test-voice.png) compares an example phrase with a sample transcript, matched action and response. [Whistle practice](test-whistle.png) shows how to reproduce a pitch pattern. [Keyboard calibration](test-keys.png) checks a shortcut without running it.

| A phrase and its response | Whistle reference |
| --- | --- |
| ![Voice test for Take five](test-voice.png) | ![Example of three notes and two gaps](test-whistle.png) |

The [hand preview](hands.png) draws 21 joints detected in a fixture image. Capture a pose here, then assign or change its action in [Commands → Hands](gestures.png).

![Wireframe of a thumbs-up in the hand calibration page](hands.png)

## Commands and settings

[Commands → Voice](voice.png) brings installed and personal phrases into one searchable list. Each phrase has a switch and an Edit button.

![English phrases and corresponding actions](voice.png)

The [phrase editor](shortcuts.png) pairs “Take five” with Pause media and a custom reply. The [Firefox example](apps.png) switches it off for one application.

![Adding a personal spoken shortcut](shortcuts.png)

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
