# Ambient

Look at a window and say **“focus here.”** Or look at a small target, magnify it and put the pointer there with a shortcut. Ambient learns where you look across your displays using a regular webcam. Gaze selects a target. You decide when to act.

**Alpha 0.3.0a1 · Linux, X11 and i3.** Start in Preview with a disposable window. The [alpha test guide](docs/alpha-testing.md) walks through setup, safe exits, known limits and what to report.

![A settled gaze point on the ultrawide center display, flanked by two portrait displays](docs/screenshots/tracking.png)

*The Workspace in Preview with simulated gaze. Ambient draws the display layout without capturing your desktop.* [View all screenshots](docs/screenshots/README.md)

You can also start without a camera. Open **Notes** to dictate an English draft, edit it and hear a selection read aloud. Try **Commands → Whistles** for a microphone-only rehearsal.

## Install on Linux

Use an **X11 session with i3**, a V4L2 camera and [uv](https://docs.astral.sh/uv/). The desktop needs Qt’s XCB system libraries, including `libxcb-cursor`, and OpenGL runtime libraries. Voice needs a microphone and PortAudio. Media control uses `playerctl`. All inference runs locally on the CPU.

From the checkout, run

```sh
./install.sh
```

Open **Ambient** from the application menu or use the executable path printed by the installer. The script installs a per-user Python 3.12 tool, a launcher and the 3.8 MB face model. The installer leaves inputs off and prints a local readiness report. Run it again to update from this checkout.

Use `./install.sh --no-models` for a first look without downloading the face model or `--no-launcher` to skip the menu entry. You can combine both flags. Open **Setup** to check what’s available and choose any downloads. See [installation and recovery](docs/alpha-testing.md#install-update-and-remove) for troubleshooting, updates and removal.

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

Keep that environment if you use its menu entry. `ambient launcher remove` removes the entry. To prepare models elsewhere, run `ambient models get gaze --directory /path/to/models` and copy that directory to the path printed by `ambient models path` on the desktop. Use `voice`, `hands`, `speech` or `all` to include optional models. Verify copied files with `ambient models check all` or check one group at a time. Mismatched files are left untouched.

</details>

## First look

1. Open **Setup** or follow the next step in **Workspace**. Choose **Start camera**. Check the eye markers in the mirror. Use **Close** if your face is small or **Wide** if you turn out of view. Choose a specific camera in **Settings → Devices** if needed.
2. Choose **Begin calibration**. Look at each dot until its ring fills. Let your head move naturally. Backspace repeats a target and Esc stops. Each display gets nine targets and five independent accuracy checks.
3. Inspect the error plot and save a useful calibration. In **Calibration → Practice pointing**, try small targets without moving the pointer. Back on your desktop in **Preview**, wait for the broken ring to close and press **Ctrl+Alt+G** to preview a point. Try **Ctrl+Alt+Z** for smaller targets.
4. Choose **Practice confirming**. Try Point, look back at the target and confirm or cancel. The request expires if you wait. Confirming here leaves your desktop unchanged.
5. Select **Control** when the results look right. Read which actions take effect immediately. **Ctrl+Alt+R** returns to Preview. **Ctrl+Alt+P** or **Stop all** releases both inputs and returns to Preview.

Each display earns its own level of control. **Pointer** allows a direct pointer move. **Window** requires the precision lens for pointing. **Preview** withholds actions. Ambient never clicks automatically. Webcam accuracy varies with position and lighting. Use **Check again** after a break, **Recenter** for a small consistent offset or a **Detailed pass** for a denser calibration. See [Getting accurate gaze](docs/live-validation.md).

| Check each display | Make commands your own |
| --- | --- |
| [![Calibration review with five example targets and errors for each display](docs/screenshots/calibration.png)](docs/screenshots/calibration.png) | [![Custom phrases for pointing, focus and workspaces](docs/screenshots/shortcuts.png)](docs/screenshots/shortcuts.png) |

## Everyday controls

**Hide panel** or **Ctrl+H** releases Ambient’s tile. A small dock keeps the input indicators and Stop within reach. Click its arrow for quick controls. Click its Ambient symbol or launch Ambient again to bring the panel back. In **Settings → Appearance**, try **Quiet background** to hide the idle ring and routine notices in other apps. The dock keeps input indicators and Stop visible. `ambient desktop --compact` opens just the dock with inputs off on first launch. Running it again leaves your current window alone.

Global shortcuts are active while the camera is running on X11. Open **Commands** to see conflicts or change the modifier keys.

For a one-key alternative, choose **Point**, **Precision lens** or **Focus window** in the Workspace. Keep Ambient in front, look at the target and press **Enter** within ten seconds. **Esc** cancels. Switching apps or letting the timer run out also cancels. If asked to confirm an ordinary action, look back and press Enter again while Workspace is active. Outside Ambient, use the global confirmation shortcut.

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

**Voice is optional.** Get the English model in **Setup**. Choose **One command** in Workspace to open the mic for just one request, or **Start voice** to leave it on between commands. With voice on, choose **Speak once** or press **Ctrl+Alt+Space** to arm. Wait for **Speak now**, look at the target and say “point here”, “focus on this window” or “move the page down”. Ambient takes the target at speech onset. By default, look back at it and confirm before the action runs. Typing and closing start disabled and always require explicit confirmation.

**Whistles are optional.** Open **Commands → Whistles** to [find your pitch range and practice](docs/whistles.md) without a camera or speech model. Use smooth glides to arm voice or cancel, or assign three to seven separate notes to a shortcut. If you whistle songs often, try **Melodies only** and the **Six notes** set. Choose **Start whistles only** after calibration to use melodies without speech. Whistled desktop actions always require confirmation in Control.

**Hand gestures** can confirm ordinary commands with a held thumbs-up. Get the hand model, choose **Attentive** in **Settings → Tracking** and enable hand gestures and thumbs-up confirmation. You can switch from Watching without reopening the camera. Start with your hand lowered after the prompt. Show an open palm to cancel.

**Spoken replies** are off by default. Install eSpeak NG and either `paplay` or `aplay`, then try **Settings → Speech → Listen**. Choose the system voice or download the 23 MB neural model. Adjust speed, volume and [spoken feedback](docs/configuration.md#spoken-replies) per profile.

**[Notes](docs/configuration.md#notes)** uses the same English voice model for dictation. Choose one phrase or a timed session, then **Dictate**. A word like “close” stays in your draft. Use **Finish** to include the last phrase. **Copy** anything you want to keep before clearing or quitting.

| Keep working with the panel hidden | Follow a tune through its closing pause |
| --- | --- |
| [![Expanded floating controls](docs/screenshots/dock.png)](docs/configuration.md#background-controls) | [![Six-note lens guide](docs/screenshots/melody-guide.png)](docs/whistles.md) |

## Local by design

Opening Ambient leaves the camera, microphone and desktop control off. Downloads are explicit. Camera frames, microphone audio, dictated text and lens images are never saved by the app. Personal preferences, fitted gaze maps and model files stay in separate local directories. [Configuration and profiles](docs/configuration.md) covers these paths, spoken shortcuts, i3 bindings and permission settings.

Use `ambient doctor` for a readable installation check or `ambient doctor --json` for scripts. Both leave devices closed. `ambient control status` reports the running session without images or transcripts. Window actions need i3 and `i3-msg`. Wayland desktop actions are unsupported.

## Developing Ambient

The [desktop architecture](docs/design.md) and [priorities](docs/roadmap.md) describe the current product. The [research lab](bench/README.md) has its own commands, fixtures, dependencies and model candidates. See the [measurement notes](docs/research/benchmarks.md) for the evidence behind the defaults.
