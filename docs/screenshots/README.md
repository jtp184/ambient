# Ambient screenshots

These are captures of the desktop app running on a private virtual X11 display or the Qt offscreen platform. The setup, sensor activity, gaze points and calibration errors are examples. See [measured results](../research/benchmarks.md) for the experiments.

## First-run setup

Confirm the camera, microphone and displays, then [choose local models](models.png). Ambient leaves both devices off. [Give a workspace a spoken nickname](setup-nicknames.png) and [listen to a voice sample](setup-voice.png). [Choose an input](setup-start.png) and select **Open calibration** to start in Preview. **Skip setup** opens Workspace. To revisit the wizard, stop both inputs and open **Settings → Devices → Setup wizard**.

![The wizard showing camera, microphone and display choices](setup.png)

## Workspace

[Workspace](workspace.png) starts with both inputs off. Use **Start camera** beside **Hide panel** in any pane. Hover over a monitor while the camera is off to see the [saved checks](saved-map.png). The outlines are targets and the filled points are estimates.

![Saved checks on two portrait displays and an ultrawide display](saved-map.png)

![Workspace before camera start](workspace.png)

[Preview](tracking.png) shows where Ambient thinks you’re looking. The same amber brackets, closing mint ring and red cross appear here and during calibration. Here the ring has closed on the center display. Compare the [narrow view](tracking-small.png) and [ultrawide view](ultrawide.png). The Calibration button opens gaze setup and practice.

![Workspace tracking the center monitor in Preview](tracking.png)

[Settings → Devices](devices.png) shows camera readiness, input choices and local models.

## Camera and sound

Switch from **Monitors** to **Camera** in Workspace. The eye brackets and hand joints follow the mirrored image. The small inset shows where your gaze falls on the current display. With the microphone on, the bars run from low to high frequencies. A steady whistle shows a frequency in hertz. The bars turn amber while a voice command is armed or in progress.

These captures use the MediaPipe [portrait](https://storage.googleapis.com/mediapipe-assets/portrait.jpg) and [hand](https://storage.googleapis.com/mediapipe-assets/thumb_up.jpg) test images with simulated gaze and generated microphone input.

| Eye markers and gaze position | Hand joints and a 1,250 Hz tone |
| --- | --- |
| [![Eye brackets and a settled gaze point on the center display](workspace-camera.png)](workspace-camera.png) | [![Tracked hand and live spectrum in Whistles only](workspace-hand.png)](workspace-hand.png) |

## Calibration and control

The first time you open **Calibration → Gaze**, check the [alignment mirror](align.png) under **Calibrate Gaze** and choose **Begin calibration**. [Gaze calibration](../live-validation.md) uses [color and shape](reticles.png) to tell you when to adjust, hold still or bring your eyes back into view. [Follow the light](follow-light.png) around each screen. Keep looking at the center as you [turn your head](head-turn.png). If the brackets stay amber when you’re in position, press **Enter** to accept the angle and hold still as the ring closes. For [nearby dots](close-pair.png), move just your eyes and follow the filled one. **Mute** or **M** toggles spoken guidance and taps.

| Follow the light | Keep watching the center | Follow the filled dot |
| --- | --- | --- |
| [![Moving light with a short trail](follow-light.png)](follow-light.png) | [![Small head turn to the left](head-turn.png)](head-turn.png) | [![A pair of nearby targets](close-pair.png)](close-pair.png) |

[Accuracy review](calibration.png) compares the gaze estimates with five check targets per display. Here the portrait displays qualify for window actions and the center display qualifies for direct pointing. **Shifts** and **Both dots** show how well the map distinguished four fresh pairs on each display.

![Calibration check plot and results by display](calibration.png)

After saving, [Saved gaze accuracy](saved-gaze.png) appears above the response settings, even with the camera off. Start the camera for **New Calibration**, [Check again](recheck.png) or **Recenter**. A recheck puts fresh scores above saved ones and flags a drop in grade. **Remove map** asks you to confirm before deleting the current map.

![Saved accuracy for three displays with the camera off](saved-gaze.png)

[Practice pointing](practice.png) compares direct pointing with the lens on 24 and 44 px targets. In this example one direct point hit a neighboring square.

[Calibration → Actions](actions.png) lets you aim, confirm or cancel in Preview. Leaving the tab ends practice.

[Desktop control](consent.png) asks for permission for this session and explains how to stop. [Workspace in Control](live.png) includes the live action buttons.

![Session control permission dialog](consent.png)

## Calibrate inputs

[Voice calibration](test-voice.png) compares your example with the transcript, matched action and reply. [Keyboard calibration](test-keys.png) checks a shortcut without running it.

[Whistle calibration](../whistles.md#calibrate-your-whistles) starts with your low and high notes. Then whistle two groups of three at any comfortable pitch. Louder notes have taller bars. Look for gaps between them. Match each [highlighted shape](whistle-check.png) before you [review the changes](whistle-review.png).

| An exact voice match | A pause between groups |
| --- | --- |
| ![Voice test for Take five](test-voice.png) | ![Three notes detected, waiting for the second group](test-whistle.png) |

[Hand calibration](hand-idle.png) shows examples before you turn on the camera. The [alignment mirror](hand-ready.png) uses the full camera view. **Preview hands** draws joints over the image and shows recognized or capturable gestures alongside it. **Capture pose** freezes [the completed hold](hand-capture.png). These captures use the [MediaPipe thumb test image](https://storage.googleapis.com/mediapipe-assets/thumb_up.jpg). Reassign, re-record or switch off either preset just as you would a recorded pose in [Commands → Hands](gestures.png).

![A right hand with colored fingertips and an illustration marked Ready to capture](hands.png)

## Commands and settings

[Commands → Voice](voice.png) keeps the phrase list next to the editor. Filter by action, source or status and switch all matches on or off together. [Nicknames](nicknames.png) lists the names Ambient found on your displays and i3 workspaces.

![The phrase library and the editor for Pause](voice.png)

The [phrase editor](shortcuts.png) pairs “Save draft” with **Ctrl+Shift+S**. Other options include launching an application or running a saved shell or Python snippet. The [Firefox example](apps.png) disables “Take five” only in that application.

![Recording a keyboard shortcut for a personal phrase](shortcuts.png)

[Tracking settings](settings.png) control the gaze marker, hold time, smoothing and attention level. [Safety](safety.png) collects confirmations and permissions. Adjust timeouts in [Calibration → Voice](test-voice.png).

![Marker, hold time, smoothing and attention settings](settings.png)

## Whistle shortcuts

[Commands → Whistles](../whistles.md) shows what the last whistle did. Each row pairs the shape with its action. Choose **Try** on a preset to open the [editor](whistles.png), then practice or assign it.

![A down-up whistle matched Move pointer in Preview](whistle-commands.png)

## Away from the panel

[Quiet background](appearance.png) hides the idle ring and routine notices outside Ambient. The [floating dock](../configuration.md#background-controls) stays reachable when the panel is hidden. The passive melody guide shows the closing pause for a six-note lens shortcut.

| Expanded dock | Waiting for the last pause |
| --- | --- |
| ![Camera and mic on, with separate controls for mic off, Preview and Stop all](dock.png) | ![Detected contour, precision lens and pause indicator](melody-guide.png) |

## Sound

[Sound → Speech](../configuration.md#spoken-replies) offers system and neural voices, a sample, speaker selection, speed, volume and optional replies. In [Sound → Cues](cues.png), choose a style for the built-in sounds and pick a tone or a short WAV for each event. The play buttons work with cues switched off.

![Sound cues with individual switches, sound choices and preview buttons](cues.png)

![Neural speaker 21 with spoken replies off](speech.png)
