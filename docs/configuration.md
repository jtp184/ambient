# Personalizing Ambient

Open **Settings** in the desktop app. Changes save to the profile selected in the sidebar. On narrow windows, use **Settings → Profiles**. A fresh installation can start without a configuration file. The first saved edit creates it. Calibration has its own storage.

## Devices and tracking

- **Devices** selects the camera, capture size, rate and microphone. Automatic looks for the first camera that returns a color frame. Selecting a particular camera keeps that choice even when it is unplugged. Refresh the microphone list to select a named input. Device changes can stop capture.
- **Calibration** controls framing. Wide uses the whole image. Center takes the largest centered square. Close uses 70% of that square’s side. Use the eye markers and try looking toward the outside displays before starting.
- **Tracking** adjusts the marker, hold time and smoothing. Longer holds reduce accidental target changes. More smoothing reduces jitter and adds lag. Start with 180 ms and 80 ms respectively.
- **Watching** (level 2) supports gaze and armed speech. **Attentive** (3) adds hand recognition with the optional model. **Off** (0) prevents starting the camera. Older levels 1 and 4 act like Off and Attentive on the desktop. Command speech always needs arming. Changing attention level or hand tracking returns to Preview. Switching between Watching and Attentive reuses the camera and keeps a continuous mic session. The Workspace indicator shows the active level, so a missing or unavailable hand model leaves it at Watching. Off stops both inputs.
- **Actions** controls confirmation, whistle activation, tones, timeouts and permissions. Whistled desktop actions require confirmation in Control. Typing and closing require both permission and explicit confirmation. A thumbs-up can only confirm ordinary actions.

See [Getting accurate gaze](live-validation.md) for calibration and recovery. The camera requests 1920 × 1080 and 20 tracking frames per second by default. The device can return a different size or rate. Check the actual values in Devices while tracking.

## Combining inputs

Choose **Practice confirming** in Workspace after saving a usable calibration. The app checks the same target and deadline as Control, with the desktop unchanged. Try a keyboard proposal, a spoken command and a direct whistle shortcut. Lower your hand after the prompt, then hold one thumb up for at least 600 ms if gesture confirmation is enabled. An open palm cancels with hand tracking on. **End practice** returns to ordinary Preview.

**One command** opens the mic, arms when the model and device are ready, then releases it on completion, cancellation or timeout. **Start voice** keeps the mic on for separately armed commands. When live whistles are enabled this becomes **Voice + whistles**. **Whistles only** leaves the speech recognizer off. Switching modes replaces the previous mic session. Choose **Mic off** to leave the camera and permission as they are.

**Ctrl+Alt+R** cancels the current request, closes the lens and returns to Preview. A continuous mic stays on. **Ctrl+Alt+P** stops both inputs. Changing profiles stops both inputs too. See the [alpha walkthrough](alpha-testing.md#try-the-attention-steps) for combinations to test.

## Background controls

**Settings → Appearance** positions the dock independently for each profile. The dock stays on the largest display by default and falls back to it if your chosen display is disconnected. Its arrow opens controls for starting a ready camera in Preview, speaking once, starting or stopping a continuous mic, cancelling, returning to Preview and quitting. A camera without a matching map brings up Calibration. You must use the full panel to grant Control. Stopping leaves the idle dock available. The global shortcut to show the panel only works with the camera on. The Ambient symbol, a normal second launch and `ambient control show` also work with the camera off. A repeat `ambient desktop --compact` leaves the existing window alone.

**Quiet background** hides the idle ring and routine notices when another app is active. Input state remains visible in a small stationary indicator or the dock. Requests, Preview results, cancellations and errors still appear. Audio feedback has separate settings. **Show the ring only for commands** also hides it when Workspace is active. **Icons only** shortens the dock. Amber on the camera indicates startup or Control.

Hiding or showing a tiled panel can move other windows. Switching between the dock and the panel clears the old gaze target and cancels the current request. Camera, continuous mic and permission stay as they were. A single command or Notes capture ends. The alignment mirror closes when you hide the panel. Finish practice or calibration first.

```toml
[appearance]
dock_screen = "auto"         # or a connected display name such as DP-2
dock_position = "top-right"  # top-left, top, top-right, bottom-left, bottom, bottom-right
quiet_background = false     # reduce visual feedback outside Ambient
compact_icons = false
hide_on_control = false
close_to_dock = false        # optional during capture, closing normally quits
marker_on_demand = false     # limit the tracking ring to active requests
```

## Notes

**Notes** works without tracking or calibration. Type or paste text, or get the English voice model and press **Dictate**. Single-phrase capture ends at a pause or after 15 seconds. Timed capture collects successive phrases. The timer includes startup. Use **Finish** to include the last phrase. **Esc**, mic off, leaving Notes, switching apps and hiding the panel discard unfinished speech.

Dictation replaces an existing command or whistle mic session and leaves the mic off afterward. If a camera is running, it keeps running. Desktop commands pause during dictation. The draft stays in memory across page and profile changes until you clear it or quit. **Clear** also clears undo history. **Copy** sends the selection or full draft to the system clipboard, where other programs may retain it.

**Read aloud** uses [Speech settings](#spoken-replies). Select a passage to hear just that part. Read up to 4,096 characters at a time. The speaker button stops playback. Spoken replies can stay off.

```toml
[notes]
continuous = false   # true for timed sessions
duration_s = 60      # 15 to 120
note_pause_ms = 576  # 256 to 1280
break_lines = false  # true for a new line after each phrase

[timing]
command_pause_ms = 320  # 160 to 960 for spoken desktop commands
```

The sliders adjust silence in 32 ms audio blocks. Try longer gaps if the first half of a thought is ending the phrase. Check the [read-speech trial](research/audio.md#dictation-boundaries) for measured tradeoffs.

## Spoken replies

**Settings → Speech** works with the camera and microphone off. Install `espeak-ng` and either `paplay` or `aplay`. Use **Listen** to audition the system voice. For more voices choose **Neural** and **Get model** or run `ambient models get speech`. Try one of the five presets or enter any speaker ID from 0 to 903. Both engines use English pronunciation.

Spoken replies take priority over tones. They announce action types and outcomes and leave out text, titles and display names. The mic stays open during playback and discards input until 240 ms after the player finishes. Press the speaker icon to silence it, or use the arm shortcut to interrupt a reply and listen with the command mic. A pending confirmation keeps its original deadline. Increase **Time to confirm** under **Actions** if you need longer.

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

Use [Commands → Whistles](whistles.md) to practice and assign tunes. This example creates a profile with four six-note shortcuts. It allows the detector when you start the mic. No profile starts a device on its own.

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

The modes are `glides` (default), `both` (glides and melodies), `melodies` and `bends` (bends and melodies). Set `whistle.arch` and `whistle.dip` to `arm`, `cancel`, `lens`, `toggle`, `mic_off`, `preview`, `stop` or `ignore`. The defaults are `arm` and `cancel` respectively. Under `[controls]`, `rising` and `falling` accept `arm`, `cancel` or `ignore`. Live detection needs `whistle` in `controls.triggers`, `desktop.whistle = true` and a running microphone. A setting of `false` for `desktop.confirm_speech` never removes confirmation for whistle requests.

Use two to six hyphenated steps from `up`, `down` and `same`, including a pitch change. Every nonempty pattern must be unique in each effective profile. In a profile, set an inherited pattern to `""` to silence it, or unset that override to inherit it again. For example, to move a Base tune from `point` to `lens`, clear `point` in the same edit. The action names are `arm`, `cancel`, `mic_off`, `preview`, `stop`, `toggle`, `lens`, `point`, `focus`, `display`, `scroll_up`, `scroll_down`, `pause`, `play` and `workspace_1` through `workspace_10`.

## Personal commands

In **Commands → Custom phrases**, add a short command, a display nickname or a workspace name. Choose an existing built-in action or a destination in your layout. For example, these settings allow “take five” and “workspace research”. On a layout with a `center` output you can also say “focus the big screen”.

```toml
[vocabulary.phrases]
"take five" = "pause"

[vocabulary.workspaces]
research = 3

[vocabulary.outputs]
"big screen" = "center"
```

For profile-specific phrases use `[profiles.reading.vocabulary.phrases]`. Matching ignores capitalization, repeated spaces and trailing sentence punctuation. Shortcuts cannot redefine built-ins, chain commands, dictate text or bypass action permissions. Typing uses the text after “type” as recognized. Check the proposed text carefully.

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
| Preferences | `~/.config/ambient/config.toml` |
| Fitted gaze maps and numeric accuracy | `~/.local/share/ambient/calibration/` |
| Downloaded models | `~/.cache/ambient/models/` |
| Application menu entry | `~/.local/share/applications/ambient.desktop` |
| Local command socket | `$XDG_RUNTIME_DIR/ambient-<uid>/desktop.sock` |

XDG configuration, data and cache locations are respected. `AMBIENT_MODELS` overrides the model directory. The socket uses a private user directory in the temporary directory if the runtime variable is absent. Files for separate camera identifiers, delivered resolutions, framing choices, display geometries and config paths coexist. **Remove map** deletes the selected calibration. Changing the desk position does not automatically invalidate it.

`ambient config defaults` prints the shared schema and ranges. Some entries are for the [offline lab](../bench/README.md) alone. The desktop uses fitted coordinates regardless of `centers`, `radius_deg` or `margin_deg`. It always verifies window identity for window-specific actions. Open listening, wake words, QR context changes and agent approvals remain lab features. Leave `feedback.target` at `"os"` for desktop commands.
