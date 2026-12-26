# Personalizing Ambient

Open **Settings** in the desktop app. Changes save to the profile selected in the sidebar. On narrow windows, use **Settings → Profiles**. A fresh installation can start without a configuration file. The first saved edit creates it. Calibration has its own storage.

## Devices and tracking

- **Devices** selects the camera, capture size, rate and microphone. Automatic looks for the first camera that returns a color frame. Selecting a particular camera keeps that choice even when it is unplugged. Refresh the microphone list to select a named input. Device changes can stop capture.
- **Calibration** controls framing. Wide uses the whole image. Center takes the largest centered square. Close uses 70% of that square’s side. Use the eye markers and try looking toward the outside displays before starting.
- **Tracking** adjusts the marker, hold time and smoothing. Choose **While tracking**, **During commands** or **Off** for the marker. The lens always shows a ring. Longer holds reduce accidental target changes. More smoothing reduces jitter and adds lag. The defaults are a 180 ms hold and 140 ms smoothing. Explicit settings from older profiles carry over. A thin amber ring means wait. A bolder mint ring means the gaze has settled.
- **Watching** (level 2) supports gaze and armed speech. **Attentive** (3) adds hand recognition with the optional model. **Off** (0) prevents starting the camera. Older levels 1 and 4 act like Off and Attentive on the desktop. Command speech always needs arming. Changing attention level or hand tracking returns to Preview. Switching between Watching and Attentive reuses the camera and keeps a continuous mic session. The Workspace indicator shows the active level, so a missing or unavailable hand model leaves it at Watching. Off stops both inputs.
- **Safety** controls speech and whistle confirmation, timeouts and permissions. Set up hand gestures and live whistles in **Commands**. Set tones and replies in **Settings → Speech**. Typing and closing require both permission and explicit keyboard or button confirmation.

See [Getting accurate gaze](live-validation.md) for calibration and recovery. The camera requests 1920 × 1080 and 20 tracking frames per second by default. The device can return a different size or rate. Check the actual values in Devices while tracking.

## Combining inputs

After saving a usable calibration, choose **Calibration → Actions → Start practice**. The app checks the same target and deadline as Control, with the desktop unchanged. Try a keyboard proposal, a spoken command and a direct whistle shortcut. Assign **Confirm** to a whistle or pose in Commands. Wait for the prompt, look back, then whistle or lower your hand and hold your confirmation pose. An open palm cancels with hand tracking on. **End practice** or leaving this tab returns to Preview, cancels pending requests and closes a mic started here.

**One command** in Workspace during Control or in Actions practice opens the mic for one request. It arms when the model and device are ready and releases the mic on completion, cancellation or timeout. For continuous input, select the microphone in the bottom bar. When both modes are available, choose **Whistles only** or **Voice + whistles**. The arrow switches modes. Click the active microphone to stop it and leave the camera on.

**Ctrl+Alt+R** cancels the current request, closes the lens and returns to Preview. A continuous mic started outside rehearsal stays on. **Ctrl+Alt+P** stops both inputs. Changing profiles stops both inputs too. See the [alpha walkthrough](alpha-testing.md#try-the-attention-steps) for combinations to test.

## Background controls

Drag the dotted grip on the dock to place it anywhere, including on another monitor. Ambient saves the display name and position in the current profile when you release the grip. Use **Settings → Appearance** to return to a preset position. The dock stays on the largest display by default and falls back to it if your chosen display is disconnected. Its arrow opens controls for starting a ready camera in Preview, speaking once, starting or stopping a continuous mic, cancelling, returning to Preview and quitting. A camera without a matching map brings up Calibration. You must use the full panel to grant Control. Stopping leaves the idle dock available. The global shortcut to show the panel only works with the camera on. The Ambient symbol, a normal second launch and `ambient control show` also work with the camera off. A repeat `ambient desktop --compact` leaves the existing window alone.

**Quiet background** hides the idle ring and routine notices when another app is active. Input state remains visible in a small stationary indicator or the dock. Requests, Preview results, cancellations and errors still appear. Audio feedback has separate settings. **Settings → Tracking → Gaze marker → During commands** also hides it between requests in Workspace. **Icons only** shortens the dock. Amber on the camera indicates startup or Control.

Hiding or showing a tiled panel can move other windows. Switching between the dock and the panel clears the old gaze target and cancels the current request. Camera, continuous mic and permission stay as they were. A one-command mic session ends. The alignment mirror closes when you hide the panel. Finish practice or calibration first.

```toml
[appearance]
dock_screen = "auto"         # or a connected display name such as DP-2
dock_position = "top-right"  # also top-left, top, bottom-left, bottom, bottom-right, free
dock_x = 120                 # free position of the collapsed dock, relative to the display
dock_y = 80
quiet_background = false     # reduce visual feedback outside Ambient
compact_icons = false
hide_on_control = false
close_to_dock = false        # optional during capture, closing normally quits
marker_on_demand = false     # limit the tracking ring to active requests
```

## Try inputs before using them

You can replay the welcome tour from **Setup**. Use the tabs under **Calibration** to isolate the step that needs work.

| Tab | Try | Look for |
| --- | --- | --- |
| Gaze | Align the camera and follow the filled dot. Skip head movements with Space. | [Five checks](live-validation.md) grade each display. A detailed pass also compares movements and landings on close pairs. **Practice pointing** scores direct and lens-assisted hits. |
| Voice | Get the English model. Choose a phrase, select **Test phrase**, wait for **Speak now** and say it once. | The meter shows the input level. Compare the transcript, matched action and reply. Try **Listen** to hear a reply. Increase **Pause after speaking** if you get cut off. |
| Whistles | Pick a [reference shape](whistles.md) and start practice. | The line rises with pitch, time runs left to right and gaps mark silence. After a pause, compare the shape and action. |
| Hands | Choose **Preview hands**, then raise one hand. | Compare your finger positions to the wireframe. Check the pose name and its current assignment. |
| Keyboard | Stop the inputs and press the displayed shortcut with the panel focused. | The local check highlights the matching command. Check global X11 conflicts in **Commands → Keyboard** with the camera running. |
| Actions | Choose **Start practice** and aim at a target. | [Confirm or cancel](live-validation.md#practice-confirming) with your actual inputs. Even a confirmed command leaves the desktop unchanged. |

Voice and whistle tests stop other inputs and leave desktop control off. Voice waits up to eight seconds for speech to start. Use Esc to stop a test. The voice test clears its result when you leave the tab. Voice commands use `timing.command_pause_ms` (320 ms by default, adjustable from 160 to 960 in 32 ms blocks).

## Hand gestures

Get the hand model in **Setup**. **Calibration → Hands → Preview hands** enables Attentive tracking, pauses desktop commands and stops the mic. The camera stays on in Preview after the test. Use **Stop all** to release it. You can turn hand tracking off in **Commands → Hands**.

1. In the wireframe preview, raise one hand and keep all fingers visible. For a custom pose, vary the finger shape. Rotating a hand or using the other hand can give the same match.
2. Choose **Capture pose**. Hold still for seven consecutive frames. Retake if needed, name the pose, choose an action and save. The profile stores 55 normalized distances between hand landmarks. It stores no camera image.
3. In **Commands → Hands**, choose an action or Off for each pose. Built-ins are thumbs up, thumbs down, index up, victory, closed fist, I love you and open palm. Open palm always cancels. Thumbs down defaults to Cancel. Thumbs up only confirms if assigned or enabled in older preferences.
4. Practice with the camera running. Lower your hand between gestures. The default hold is 600 ms. Hand-triggered desktop actions require confirmation. After a prompt, lower your hand again, look at the target and hold a confirmation pose. Similar poses can be ambiguous. Choose distinct shapes and test each one.

```toml
[hands]
hold_ms = 600

[hands.bindings]
Thumb_Up = "confirm"
Closed_Fist = "lens"
Victory = "point"
Pointing_Up = "scroll_up"
```

## Spoken replies

**Settings → Speech** works with the camera and microphone off. Install `espeak-ng` and either `paplay` or `aplay`. Use **Listen** to audition the system voice. For more voices choose **Neural** and **Get model** or run `ambient models get speech`. Try one of the five presets or enter any speaker ID from 0 to 903. Both engines use English pronunciation.

Spoken replies take priority over tones. By default they announce action types and outcomes without reading transcripts or window titles. A phrase can have its own reply. A confirmation prompt still describes the proposed action. Ambient uses your reply after success or in a labeled preview. Failed and cancelled actions skip it. **Reply only** speaks the configured response directly. With replies off, messages still appear on screen. The mic stays open during playback and discards input until 240 ms after the player finishes. Press the speaker icon to silence it, or use the arm shortcut to interrupt a reply and listen with the command mic. A pending confirmation keeps its original deadline. Increase **Time to confirm** under **Settings → Safety** if you need longer.

```toml
[feedback]
voice = "silent"   # "verbal" enables replies
engine = "system"  # or "neural"
speaker = 21
speed = 100        # 75 to 150 percent
volume = 65        # 1 to 100 percent
```

New configurations set Quiet to silent. Existing profiles inherit shared settings unless overridden. To silence an older Quiet profile, switch to Quiet and turn off spoken replies.

## Profiles

**Base** supplies shared settings. **Quiet** limits arming to the hotkey and disables gestures, whistles and tones. **Careful** adds confirmation to routine actions, including direct pointing and focusing. Create a profile to inherit Base and customize only what differs. Lists replace inherited lists. Choose **Make default** to start with that profile. Switching stops the camera and microphone. Enabling Control is always a separate choice.

The desktop and configuration commands look for `--config FILE` first, then `AMBIENT_CONFIG`, then `$XDG_CONFIG_HOME/ambient/config.toml` (usually `~/.config/ambient/config.toml`). Use different files for different people. A named profile inherits the physical layout and shares a gaze map when the camera setup matches.

```sh
ambient config path
# Optional on a fresh installation. Refuses to overwrite an existing file.
ambient config init
ambient config list
ambient config diff --profile quiet --set desktop.dwell_ms=260
ambient config save --profile quiet --set desktop.dwell_ms=260
ambient config show --profile quiet
ambient config save --profile quiet --unset desktop.dwell_ms
ambient config check
ambient desktop --profile careful
```

`show`, `diff` and `check` accept temporary TOML overrides. `save` edits Base unless a profile is named, validates the entire file, preserves unrelated comments and replaces an unchanged file atomically. Use `--unset` to inherit a setting again. Select **Reload from disk** in Profiles after editing outside the app. A second launch brings the running instance forward.

For example, append this to the initial file to add a Reading profile. Set the top-level `default_profile` with `ambient config save --set 'default_profile="reading"'`.

```toml
[profiles.reading.desktop]
dwell_ms = 260
smoothing_ms = 110
show_marker = true

[profiles.reading.controls]
triggers = ["hotkey"]
disabled_actions = ["close", "type"]
confirm_actions = ["move"]

[profiles.reading.timing]
confirm_ms = 5000
```

## Whistle settings

Use [Calibration → Whistles](whistles.md) to practice and **Commands → Whistles** to assign actions. This example creates a profile with four six-note shortcuts. It allows the detector when you start the mic. No profile starts a device on its own.

```toml
[profiles.music.desktop]
whistle = true

[profiles.music.whistle]
mode = "melodies"
low_hz = 1000
high_hz = 4000
quick_notes = true
pause_ms = 384
guidance = true

[profiles.music.whistle.patterns]
lens = "up-up-same-down-down"
point = "down-down-same-up-up"
cancel = "down-up-up-down-up"
mic_off = "same-down-down-down-same"
```

The modes are `glides` (default), `both` (glides and melodies), `melodies` and `bends` (bends and melodies). Assign a command below or `ignore` to `controls.rising`, `controls.falling`, `whistle.arch` or `whistle.dip`. A rise or arch defaults to `arm` and a fall or dip to `cancel`. Live detection needs `whistle` in `controls.triggers`, `desktop.whistle = true` and a running microphone.

To point and confirm using glides, try this profile in confirmation practice.

```toml
[profiles.glides.desktop]
whistle = true
confirm_whistle = true

[profiles.glides.whistle]
mode = "glides"

[profiles.glides.controls]
rising = "point"
falling = "confirm"
```

**Settings → Safety → Confirm whistled actions** defaults to on. Set `desktop.confirm_whistle = false` to allow direct whistle actions in Control. Explicit `controls.confirm_actions` and `controls.confirm_sources` requirements still apply. Speech armed by whistle always requires confirmation for desktop actions.

Use two to six hyphenated steps from `up`, `down` and `same`, including a pitch change. Every nonempty pattern must be unique in each effective profile. In a profile, set an inherited pattern to `""` to silence it, or unset that override to inherit it again. For example, to move a Base tune from `point` to `lens`, clear `point` in the same edit. The action names are `arm`, `cancel`, `confirm`, `mic_off`, `preview`, `stop`, `toggle`, `lens`, `point`, `focus`, `display`, `scroll_up`, `scroll_down`, `pause`, `play` and `workspace_1` through `workspace_10`.

## Personal commands

**Commands → Voice** lists installed and personal phrases together. Search for words or an action. Each switch affects just that phrase in the selected profile. For example, turning off “point here” leaves “move pointer here” alone. **Edit** changes the words, action or reply. Saving different words turns off the original phrase and gives the new one its previous switch setting. You can enable both at any time. **Display and workspace nicknames** creates variants such as “focus the big screen” and “workspace research”.

Choose **Reply only** to respond without sending desktop input. Enter up to 240 printable characters. Other actions can have a reply or use the standard feedback. All live speech uses the same arming and gaze workflow. **Calibration → Voice** tests recognition and replies without a camera.

For different commands across applications, use **Find apps** in Commands → Voice. Pick an open i3 app from **Edit phrases for**, or press **+** and enter its window class. Turn a phrase off, edit its action or reply, or add one that only works here. The undo arrow restores an inherited phrase. Pick **All apps** to edit the defaults. You can simulate an app in **Calibration → Voice** with the same selector.

Live commands choose the application automatically from the window under your gaze at speech onset. They use the X11 window class, so two windows with the same class share phrases. Look well inside a single window. When no class can be determined, the default phrases apply. The editor selection never directs live actions. The active profile still controls all permissions and confirmation rules. You can also make separate profiles such as Reading and Editor.

The following example assumes a `center` output. Leave out the output nickname if you use different names.

```toml
[vocabulary.phrases]
"take five" = "pause"
"hello there" = "reply"

[vocabulary.responses]
"take five" = "Enjoy your break."
"hello there" = "Good afternoon."

[vocabulary.enabled]
"move the page down a bit" = false

[vocabulary.workspaces]
research = 3

[vocabulary.outputs]
"big screen" = "center"

[vocabulary.applications.firefox.enabled]
"take five" = false

[vocabulary.applications.firefox.phrases]
"next section" = "scroll down"

[profiles.reading.vocabulary.enabled]
"take five" = false

[profiles.reading.vocabulary.actions]
"point here" = "focus"
```

Matching ignores capitalization, repeated spaces and trailing sentence punctuation. Use lowercase app classes, quoting names with dots. Use normalized lowercase keys in `enabled`, `actions` and `responses`. A profile inherits Base values unless it overrides them. Removing an override with `ambient config save --profile reading --unset 'vocabulary.enabled."take five"'` restores inheritance. You can switch the “type …” prefix off or edit its reply. Its action is fixed. It takes the recognized words after “type” and requires typing permission. Review the proposed text before confirming. Custom phrases cannot supply dictated text or bypass permissions.

## Keyboard and i3

The default modifier pair is Ctrl+Alt. Choose Super+Alt or Super+Shift in **Commands → Keyboard** if a shortcut conflicts. To supply your own i3 bindings, disable Ambient’s shortcuts there and bind the same actions through the local socket. Use absolute paths if i3 does not inherit your shell’s PATH.

```i3
bindsym $mod+h exec --no-startup-id ambient control toggle
bindsym $mod+g exec --no-startup-id ambient control point
bindsym $mod+z exec --no-startup-id ambient control lens
bindsym $mod+f exec --no-startup-id ambient control focus
bindsym $mod+space exec --no-startup-id ambient control arm
bindsym --release $mod+Return exec --no-startup-id ambient control confirm
bindsym $mod+Escape exec --no-startup-id ambient control cancel
bindsym $mod+m exec --no-startup-id ambient control mic-off
bindsym $mod+r exec --no-startup-id ambient control preview
bindsym $mod+p exec --no-startup-id ambient control stop
```

`ambient control display` focuses the gazed output. `hide`, `show` and `toggle` control panel visibility. `preview` cancels pending actions and revokes Control. `status` prints JSON including `compact`, `attention` (off, starting, watching or attentive), `control`, `rehearsing`, `mic_mode`, `one_command`, `armed`, `listening` and `confirm`. It omits gaze coordinates, titles and transcripts. Commands require a running instance. Other processes running as your user can issue these shortcuts. The socket has no operation to start sensors, grant control, supply text or inject arbitrary input.

## Storage and advanced settings

| What | Usual location |
| --- | --- |
| Preferences, configured app classes, phrases, replies and pose measurements | `~/.config/ambient/config.toml` |
| First-use tour completion | `~/.local/share/ambient/tour-complete` |
| Fitted gaze maps and numeric accuracy | `~/.local/share/ambient/calibration/` |
| Downloaded models | `~/.cache/ambient/models/` |
| Application menu entry | `~/.local/share/applications/ambient.desktop` |
| Local command socket | `$XDG_RUNTIME_DIR/ambient-<uid>/desktop.sock` |

XDG configuration, data and cache locations are respected. `AMBIENT_MODELS` overrides the model directory. The socket uses a private user directory in the temporary directory if the runtime variable is absent. Files for separate camera identifiers, delivered resolutions, framing choices, display geometries and config paths coexist. **Remove map** deletes the selected calibration. Changing the desk position does not automatically invalidate it.

`ambient config defaults` prints the shared schema and ranges. Some entries are for the [offline lab](../bench/README.md) alone. The desktop uses fitted coordinates regardless of `centers`, `radius_deg` or `margin_deg`. It always verifies window identity for window-specific actions. Open listening, wake words, QR context changes and agent approvals remain lab features. Leave `feedback.target` at `"os"` for desktop commands.
