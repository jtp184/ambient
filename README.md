# Ambient

Look at a window and say **“focus here.”** Or look at a small target, magnify it and put the pointer there with a shortcut. Ambient learns where you look across your displays using a regular webcam. Gaze selects a target. You decide when to act.

**Alpha 0.4.0a3 · Linux, X11 and i3.** Try the camera-free demo first. The [alpha test guide](docs/alpha-testing.md) walks through setup, safe exits, known limits and what to report.

![A settled gaze point on the ultrawide center display, flanked by two portrait displays](docs/screenshots/tracking.png)

*The Workspace in Preview with simulated gaze. Ambient draws the display layout without capturing your desktop.* [View all screenshots](docs/screenshots/README.md)

**Calibration** is the place to try inputs. You can check keys, calibrate whistles and test English phrase recognition without a camera. In **Commands**, choose what each phrase, hand pose or whistle should do.

## Install on Linux

Use an **X11 session with i3**, a V4L2 camera and [uv](https://docs.astral.sh/uv/). The desktop needs Qt’s XCB system libraries, including `libxcb-cursor`, and OpenGL runtime libraries. Voice needs a microphone and PortAudio. Media control uses `playerctl`. All inference runs locally on the CPU.

From the checkout, run

```sh
./install.sh
```

Open **Ambient** from the application menu or use the executable path printed by the installer. The script installs a per-user Python 3.12 tool, a launcher and the 3.8 MB face model. The installer leaves inputs off and prints a local readiness report. Run it again to update from this checkout.

Use `./install.sh --no-models` for a first look without downloading the face model or `--no-launcher` to skip the menu entry. You can combine both flags. Open **Settings → Devices** to check what’s available and choose any downloads. See [installation and recovery](docs/alpha-testing.md#install-update-and-remove) for troubleshooting, updates and removal.

Quit Ambient before resetting it. Run `./install.sh --clear-config` to reset the welcome tour and delete the active configuration file, including one selected through `AMBIENT_CONFIG`. Use `--clear-cache` to delete Ambient’s XDG cache, including downloaded models stored there. Use both flags to reset both. The installer downloads the face model again after clearing the cache unless you add `--no-models`. Calibration maps and model stores outside Ambient’s cache are kept.

<details>
<summary>Install in a Python environment or prepare an offline desk</summary>

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install .
ambient models get gaze
ambient launcher install
ambient
```

Keep that environment if you use its menu entry. `ambient launcher remove` removes the entry. To prepare models elsewhere, run `ambient models get gaze --directory /path/to/models` and copy that directory to the path printed by `ambient models path` on the desktop. Use `voice`, `hands`, `speech`, `depth` or `all` to include optional models. Verify copied files with `ambient models check all` or check one group at a time. Mismatched files are left untouched.

</details>

## First look

Choose **Try demo** in the welcome tour. In the [simulated Workspace](docs/screenshots/tour-demo.png), choose **Point** and watch the mint ring close. Press **Enter** to select the target and **Enter** again to confirm, or **Esc** to cancel. Only the example pointer moves. To replay the tour, choose **Setup tour** in Workspace with inputs off or **Settings → Appearance → Replay tour**.

1. Choose **Set up gaze** in the tour. The mint outline marks the next control. Download the gaze model if needed, then choose **Start camera** at the top of the panel. Check for a marker over each eye. Use **Close** if your face is small or **Wide** if you turn out of view. Choose a specific camera in **Settings → Devices** if needed.
2. In **Calibration → Gaze**, choose **Begin calibration**. Follow [one moving light](docs/screenshots/follow-light.png). Allow about 45 seconds for one display. When it stops, keep looking until the mint ring closes and you hear a tap. Press **M** to mute the instructions and taps. Keep looking at the center during [head movements](docs/screenshots/head-turn.png). **Enter** accepts a difficult pose and **Space** skips the remaining movements. When two dots appear, move just your eyes to the filled one. **P** pauses, **Backspace** repeats a target and **Esc** exits.
3. Inspect the five accuracy checks and the separate results for nearby dots. Save a useful calibration. With the camera off, hover over a display in Workspace to see its last checks. In **Calibration → Gaze → Practice pointing**, compare direct pointing and the lens on 24 and 44 px squares. Try to hit both neighbors in each pair.
4. Open **Calibration → Actions → Start practice**. Choose Point, look at a target and press **Enter** once the mint ring closes. Look back at the target and press Enter again to confirm, or **Esc** to cancel. Confirming here leaves your desktop unchanged.
5. Select **Control** when the results look right. Read which actions take effect immediately. **Ctrl+Alt+R** returns to Preview. **Ctrl+Alt+P** or **Stop all** releases both inputs and returns to Preview.

The gaze ring steadies as you settle and dims during fast glides, including moves between displays. Only the ring uses prediction. Gaze-based commands keep their hold and targeting checks. Adjust **Settings → Tracking → Smoothing** to trade steadiness for response time. When more than one face is visible, Ambient prefers the nearest by estimated depth. A change of subject interrupts the hold.

Each display earns its own level of control. **Pointer** allows a direct pointer move. **Window** requires the precision lens for pointing. **Preview** withholds actions. Ambient never clicks automatically. Webcam accuracy varies with position and lighting. Use **Check again** after a break or **Recenter** for a small consistent offset. See [Getting accurate gaze](docs/live-validation.md).

| Check each display | Make commands your own |
| --- | --- |
| [![Calibration review with five example targets and errors for each display](docs/screenshots/calibration.png)](docs/screenshots/calibration.png) | [![Editing a spoken command and its reply](docs/screenshots/shortcuts.png)](docs/screenshots/shortcuts.png) |

## Explore the scene

In **Preview** with the mic off, select **3D scene** in Workspace. The same button switches back to the display map. If needed, choose **Get depth model** and **Start camera** separately. You can explore the scene before calibrating gaze.

| The full camera view in 3D | A hand pose with tracked joints |
| --- | --- |
| [![Cats and dogs projected as Gaussian splats from one camera frame](docs/screenshots/scene.png)](docs/screenshots/README.md#scene-previews) | [![Projected joints and colored fingertips on the mirrored hand](docs/screenshots/hand-depth.png)](docs/screenshots/README.md#scene-previews) |

Drag to orbit the **Splats** view and scroll to zoom. Click a subject to pause and highlight its depth. Switch to **Depth** or **Color** to compare the same frame. The [Gaze and Hands mirrors](docs/configuration.md#3d-scene-and-camera-depth) open the same viewer, with markers attached to the detected eyes and hand joints.

The optional 27.3 MB model runs locally. [Depth](docs/research/scene-depth.md) is relative within each image. As you drag, the viewer lowers render resolution, shades curved surfaces and softly fills some hidden edges using nearby background colors. Release to see full detail. A single camera can still leave gaps. Scene frames stay in memory and never determine desktop targets. **Esc** closes the view. **Stop all** also turns off the camera.

## Everyday controls

The panel floats without a titlebar in i3. It opens at half the width and height of your focused display. Drag the page heading to move it or an edge or corner to resize it. **Hide panel** or **Ctrl+H** puts it away. A small dock keeps the input indicators and Stop within reach. Drag the dotted grip anywhere on a display. Ambient remembers the position in your profile. Click the arrow for quick controls. Click its Ambient symbol or launch Ambient again to bring the panel back. In **Settings → Appearance**, try **Quiet background** to hide the idle ring and routine notices in other apps. The dock keeps input indicators and Stop visible. `ambient desktop --compact` opens just the dock with inputs off on first launch. Running it again leaves your current window alone.

With inputs off, try **Calibration → Keyboard** to check a shortcut locally. Global shortcuts are active while the camera is running on X11. Open **Commands → Keyboard** to see conflicts or change the modifier keys. **Ctrl+Q** quits when Ambient has focus.

In Preview, **Workspace** shows tracking and the next setup step. Practice controls are in **Calibration**. In Control, choose **Point**, **Precision lens** or **Focus window** in Workspace. Keep Ambient in front, look at the target and press **Enter** within ten seconds. **Esc** cancels. Switching apps or letting the timer run out also cancels. If asked to confirm an ordinary action, look back and press Enter again while Workspace is active. Outside Ambient, use the global confirmation shortcut.

| Shortcut | What it does |
| --- | --- |
| Ctrl+Alt+H | Hide or show the panel |
| Ctrl+Alt+G | Move the pointer to the settled gaze point |
| Ctrl+Alt+Z | Open the precision lens, zoom in again or step back |
| Ctrl+Alt+F / D | Focus the window / display under your gaze |
| Ctrl+Alt+Space | Arm one voice command with the microphone on |
| Ctrl+Alt+Enter / Esc | Confirm / cancel |
| Ctrl+Alt+M | Turn off the microphone and keep gaze tracking on |
| Ctrl+Alt+R | Return to Preview and cancel the request |
| Ctrl+Alt+P | Stop camera and microphone |

In the lens, look at the enlarged target, wait for the ring to settle and press **G** to point. Use **Z** for another zoom, **F** to focus or **Esc** to leave. The lens freezes one crop in memory and closes after ten seconds of inactivity.

## Choose what to say and do

**Voice.** Get the English voice model in **Settings → Devices**. In **Calibration → Voice**, select a phrase, choose **Test phrase** and wait for **Speak now**. Say it once, then pause. Compare the transcript with the expected command. Testing sends no desktop actions.

**Phrases and replies.** In **Commands → Voice**, use **Ctrl+F**, filter by action or status, then select a phrase to edit it. Choose **Test voice** to try the selected phrase. Switch individual phrases or the filtered set on or off. Choose [**Nicknames**](docs/screenshots/nicknames.png) to see automatically detected displays and i3 workspaces. **Find apps** lets you [customize commands per application](docs/configuration.md#personal-commands).

Try “take five” with **Pause media** and the reply “Enjoy your break.” Or use **Reply only**. Enable **Spoken replies** in **Settings → Sound → Speech**. Both the system voice and optional [23 MB neural voice](docs/configuration.md#spoken-replies) need eSpeak NG and either `paplay` or `aplay`.

**Sound cues.** In **Settings → Sound → Cues**, choose Classic, Mellow, Wood or Glass. Preview any event and pick from nine built-in sounds or a short local WAV. [Cue volume](docs/configuration.md#sound-cues) is independent of speech.

**Custom actions.** In the [voice editor](docs/screenshots/shortcuts.png), record or type a hotkey, choose an application, or save a shell or Python snippet. These actions always require explicit confirmation in Control. Scripts run as your user. Review any configuration you import.

**Live speech.** In Control, choose **One command** in Workspace to use the mic once, or use the microphone button in the footer for continuous voice. With voice on, choose **Speak once** or press **Ctrl+Alt+Space**. Wait for **Speak now**, look at the target and say “point here” or “focus here”. Ambient uses your gaze at speech onset. Adjust timing in **Calibration → Voice** and permissions in **Settings → Safety**. Typing and closing start locked and always need explicit confirmation.

**Approvals.** In **Settings → Safety**, you can independently allow a mapped whistle or hand pose to approve typing, closing windows, sending hotkeys, launching apps and running scripts. Both permissions start off. Try a harmless command first. A false match can approve a real action.

**Whistles.** Choose **Calibration → Whistles → Start calibration**. [Measure your range and pauses](docs/whistles.md), match the highlighted patterns, then review and save. Pitch can vary while measuring pauses. Taller, brighter [bars](docs/screenshots/test-whistle.png) mean louder sound. Leave a clear gap between notes. An amber dash means the detector is unsure of the pitch. In **Commands → Whistles**, check what each pattern does and the outcome of the last match. Try mapping a rising glide to **Move pointer** and a falling glide to **Confirm**. Enable **Live whistles**. In **Calibration → Actions**, start practice and use the mic button in the footer for **Whistles only**. Then look at a target, whistle up, wait for the prompt and whistle down. You can also use bends or three to seven separate notes. Direct whistled actions ask first by default.

**Hands.** **Calibration → Hands** shows [labeled examples](docs/screenshots/hand-idle.png) with the camera off and a [full camera mirror](docs/screenshots/hand-ready.png) when it’s on. Get the hand model, then choose **Preview hands**. Watch the [illustrations](docs/screenshots/hands.png) show the nearest hands, recognized gestures and capture readiness. Record a pose for either hand, a specific side or both hands together. **End preview** leaves the camera on. **Stop all** turns it off. In **Commands → Hands**, search, assign, disable or replace a pose. Open palm starts with Cancel and closed fist starts off. Lower both hands between gestures. [See the hand setup guide](docs/configuration.md#hand-gestures).

| Keep working with the panel hidden | Follow a tune through its closing pause |
| --- | --- |
| [![Expanded floating controls](docs/screenshots/dock.png)](docs/configuration.md#background-controls) | [![Six-note lens guide](docs/screenshots/melody-guide.png)](docs/whistles.md) |

## Local by design

Opening Ambient leaves the camera, microphone and desktop control off. Downloads are explicit. Camera frames, microphone audio, dictated text, depth maps, reconstructions and lens images are never saved by the app. Phrases, replies, application arguments, snippets, custom sound paths and hand proportions are saved in your preferences. Fitted gaze maps and model files stay in separate local directories. [Configuration and profiles](docs/configuration.md) covers these paths, spoken shortcuts, i3 bindings and permission settings.

Use `ambient doctor` for a readable installation check or `ambient doctor --json` for scripts. Both leave devices closed. `ambient control status` reports the running session without images or transcripts. Window actions need i3 and `i3-msg`. Wayland desktop actions are unsupported.

## Developing Ambient

The [desktop architecture](docs/design.md) and [priorities](docs/roadmap.md) describe the current product. The [research lab](bench/README.md) has its own commands, fixtures, dependencies and model candidates. See the [measurement notes](docs/research/benchmarks.md) for the evidence behind the defaults.
