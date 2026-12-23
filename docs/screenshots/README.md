# Ambient screenshots

These are captures of the desktop app running on a private virtual X11 display or the Qt offscreen platform. The setup, sensor activity, gaze points and calibration errors are examples. See [measured results](../research/benchmarks.md) for the experiments.

## Workspace

[First launch](workspace.png) starts with both inputs off. The display map mirrors the position and orientation of the monitors.

![Workspace before camera start](workspace.png)

[Preview](tracking.png) shows where Ambient thinks you’re looking. The center display is highlighted and the marker shows the settled target.

![Workspace tracking the center monitor in Preview](tracking.png)

[Setup](setup.png) guides you through the next available step and optional inputs.

## Calibration and control

[Accuracy review](calibration.png) compares the measured estimates with the five check targets on each display. Here the portrait displays qualify for window actions and the center display qualifies for direct pointing.

![Calibration check plot and results by display](calibration.png)

[Check again](recheck.png) compares fresh scores with the saved calibration and flags a drop in grade.

[Desktop control](consent.png) asks for permission for this session and explains how to stop.

![Session control permission dialog](consent.png)

## Commands and settings

[Voice commands](voice.png) shows the phrases to use while looking at a target and which actions are locked.

![English phrases and corresponding actions](voice.png)

[Custom phrases](shortcuts.png) lets you add a phrase, a display nickname or a workspace name without editing a file.

![Adding a personal spoken shortcut](shortcuts.png)

[Tracking settings](settings.png) controls how long your gaze must settle, smoothing and attention level.

![Marker, hold time, smoothing and hand settings](settings.png)

## Whistle shortcuts

[Whistles](../whistles.md) lets you practice without desktop actions. The six-note collection pairs a contour and a text description with each action. The example below shows the editor before assignment.

![The six-note precision lens melody and suggested shortcuts](whistles.png)

## Away from the panel

[Quiet background](appearance.png) hides the idle ring and routine notices outside Ambient. The [floating dock](../configuration.md#background-controls) stays reachable when the i3 tile is hidden. The passive melody guide shows the closing pause for a six-note lens shortcut.

| Expanded dock | Waiting for the last pause |
| --- | --- |
| ![Camera and mic on, with separate controls for mic off, Preview and Stop all](dock.png) | ![Detected contour, precision lens and pause indicator](melody-guide.png) |

## Notes and reading

The [Notes workspace](../configuration.md#notes) can take dictation without a camera. The sample draft below is illustrative text.

![English dictation and a local text draft with read, undo, copy and clear controls](notes.png)

[Speech settings](../configuration.md#spoken-replies) offer system and neural voices, a sample, speaker selection, speed, volume and optional replies.

![Neural speaker 21 with spoken replies off](speech.png)
