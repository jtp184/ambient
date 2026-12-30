# Personalizing Ambient

Open **Settings** in the desktop app. Changes save to the profile selected in the sidebar. On narrow windows, use **Settings → Profiles**. A fresh installation can start without a configuration file. The first saved edit creates it. Calibration has its own storage.

## Devices and tracking

- **Devices** selects the camera, capture size, rate and microphone. Automatic looks for the first camera that returns a color frame. Selecting a particular camera keeps that choice even when it is unplugged. Refresh the microphone list to select a named input. Device changes can stop capture.
- **Calibration** controls framing. Wide uses the whole image. Center takes the largest centered square. Close uses 70% of that square’s side. Use the eye markers and try looking toward the outside displays before starting.
- **Tracking** adjusts the marker, hold time and smoothing. Choose **While tracking**, **During commands** or **Off** for the marker. The lens always shows a ring. Longer holds reduce accidental target changes. More smoothing reduces jitter and adds lag. The ring glides between frames, steadies on small corrections and becomes translucent during fast sweeps. It briefly predicts consistent movement. Set smoothing to **0 ms** to disable both effects. Prediction never advances a hold or changes a command target. The defaults are a 180 ms hold and 140 ms smoothing. Explicit settings from older profiles carry over. Amber brackets mean aim, a filling mint ring means hold, and a complete ring means ready. A red cross briefly marks tracking loss.
- **Watching** (level 2) supports gaze and armed speech. **Attentive** (3) adds hand recognition with the optional model. **Off** (0) prevents starting the camera. Older levels 1 and 4 act like Off and Attentive on the desktop. Command speech always needs arming. Changing attention level or hand tracking returns to Preview. Switching between Watching and Attentive reuses the camera and keeps a continuous mic session. The Workspace indicator shows the active level, so a missing or unavailable hand model leaves it at Watching. Off stops both inputs.
- **Safety** controls confirmation and permissions. **Calibration → Voice → Timing** adjusts time to start speaking, pause after speaking and time to confirm. The last setting applies to every input.
- **Sound** has separate controls for [spoken replies](#spoken-replies) and [sound cues](#sound-cues).

See [Getting accurate gaze](live-validation.md) for calibration and recovery. The camera requests 1920 × 1080 and 20 tracking frames per second by default. The device can return a different size or rate. Check the actual values in Devices while tracking.

## 3D scene and camera depth

Choose **Preview**, turn the microphone off and finish any practice or pending action. In Workspace, press **3D scene** to show the camera scene. Press it again in the same spot to return to the display map. You don’t need to save a gaze map first.

If the camera is off, choose **Start camera** when you’re ready. Ambient needs the gaze model to start the camera. **Get depth model** asks before downloading the optional 27.3 MB model. You can also run `ambient models get depth` and verify it with `ambient models check depth`. The scene starts once the camera is running and the model is ready.

### Inspect a camera frame

| Open | Image and markers |
| --- | --- |
| **Workspace → 3D scene** | The full mirrored view. Detected eyes and any enabled hand tracking share the same frame. |
| **Calibration → Gaze → Show mirror → 3D scene** | The full camera image, including areas outside a Center or Close crop. Ambient maps the eye markers back into this image. The alignment mirror keeps the framing you chose. |
| **Calibration → Hands → Preview hands → 3D scene** | The displayed hand mirror and its matching joints. Finish recording first. A captured pose stays frozen when you inspect it and when you return. |

Try holding one hand in front of the background. In **Splats**, drag or use the arrow keys to orbit. Scroll or press **+** or **−** to zoom. **Front** or **Home** faces the camera at 100% zoom. Toggle **Markers** to see the underlying image. **Depth** colors nearby areas amber and distant areas purple. **Color** shows the mirrored camera frame.

- **Pause** freezes the image you see, even if a new frame is being processed. Click a surface or choose **Eyes** or a palm to pause and highlight that depth. Other layers dim and **Color** blurs them. **All depths** clears the highlight.
- **Live** updates at about three new exposures per second or fewer, depending on the CPU. You can orbit between exposures. While dragging, the viewer uses a smaller image and restores full detail on release. With the image focused, **Space** toggles playback. Switching to another window pauses updates.
- **New frame** takes a fresh sample while paused and clears focus. A captured pose has no live or refresh controls.

[Depth](research/scene-depth.md) is relative to the current image. Reflections and thin edges can confuse the model. Subtle shading follows surface contours. Soft background color fills some newly exposed areas. These areas cannot be picked, and larger turns can still show gaps. The scene cannot measure physical distances, identify objects or supply action targets.

**Esc** closes the scene and returns to the display map or mirror. Closing the scene leaves the camera running if it was on. **Stop camera** or **Stop all** releases it. Ambient keeps the images in memory. The preview is visible to anyone viewing your shared screen.

## Combining inputs

After saving a usable calibration, choose **Calibration → Actions → Start practice**. The app checks the same target and deadline as Control, with the desktop unchanged. Try a keyboard proposal, a spoken command and a direct whistle shortcut. Assign **Confirm** to a whistle or pose in Commands. Wait for the prompt, look back, then whistle or lower both hands and hold your confirmation pose. The default Cancel pose is a held open palm. **End practice** or leaving this tab returns to Preview, cancels pending requests and closes a mic started here.

**One command** in Workspace during Control or in Actions practice opens the mic for one request. It arms when the model and device are ready and releases the mic on completion, cancellation or timeout. For continuous input, select the microphone in the bottom bar. When both modes are available, choose **Whistles only** or **Voice + whistles**. The arrow switches modes. Click the active microphone to stop it and leave the camera on.

**Ctrl+Alt+R** cancels the current request, closes the lens and returns to Preview. A continuous mic started outside rehearsal stays on. **Ctrl+Alt+P** stops both inputs. Changing profiles stops both inputs too. See the [alpha walkthrough](alpha-testing.md#try-the-attention-steps) for combinations to test.

## Approving sensitive actions

In **Settings → Safety**, allow typing or closing windows separately. Both start locked. Typing, closing windows, sending hotkeys, launching applications and running scripts always need a separate confirmation. By default, approve them with the on-screen confirmation button or global shortcut.

You can also allow whistles, hand poses or both to approve these actions. Assign **Confirm** in **Commands** and enable the corresponding approval switch in **Safety**. These permissions apply to the entire profile. A false match could send text or run a saved script. Test with a disposable window and a harmless action first. Keep **Voice + whistles** on to whistle a reply to a voice request. Wait for playback to finish. For a pose, lower both hands after the request before making the gesture. Target and timeout checks still apply.

```toml
[desktop]
allow_typing = false
allow_close = false
allow_whistle_confirmation = false
allow_gesture_confirmation = false
```

## Background controls

Drag the dotted grip on the dock to place it anywhere, including on another monitor. Ambient saves the display name and position in the current profile when you release the grip. Use **Settings → Appearance** to return to a preset position. The dock stays on the largest display by default and falls back to it if your chosen display is disconnected. Its arrow opens controls for starting a ready camera in Preview, speaking once, starting or stopping a continuous mic, cancelling, returning to Preview and quitting. A camera without a matching map brings up Calibration. You must use the full panel to grant Control. Stopping leaves the idle dock available. The global shortcut to show the panel only works with the camera on. The Ambient symbol, a normal second launch and `ambient control show` also work with the camera off. A repeat `ambient desktop --compact` leaves the existing window alone.

**Quiet background** hides the idle ring and routine notices when another app is active. Input state remains visible in a small stationary indicator or the dock. Requests, Preview results, cancellations and errors still appear. Audio feedback has separate settings. **Settings → Tracking → Gaze marker → During commands** also hides it between requests in Workspace. **Icons only** shortens the dock. Amber on the camera indicates startup or Control.

On i3 the panel requests a floating window on the focused display. The initial width and height are half the display’s. Switching between the dock and the panel clears the old gaze target and cancels the current request. Camera, continuous mic and permission stay as they were. A one-command mic session ends. The alignment mirror closes when you hide the panel. Finish practice or calibration first.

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

With inputs off, choose **Setup tour** in Workspace or **Settings → Appearance → Replay tour**. **Try demo** lets you aim, confirm and cancel with a simulated pointer. Follow the mint outline to try each step, or keep moving through the tour with devices off. If you leave a step to explore, choose **Resume** to return. Use the tabs under **Calibration** to isolate the step that needs work.

| Tab | Try | Look for |
| --- | --- | --- |
| Gaze | Align the camera and follow the filled dot. If a movement stays amber, press Enter to use your pose. | [Five checks](live-validation.md) grade each display. Close pairs compare movements and landings. **Practice pointing** scores direct and lens-assisted hits. |
| Voice | Get the English model. Choose a phrase, select **Test phrase**, wait for **Speak now** and say it once. | The meter shows the input level. Compare the transcript, matched action and reply. Try **Listen** to hear a reply. Increase **Pause after speaking** if you get cut off. |
| Whistles | Start [guided calibration](whistles.md). Hold a low note and a high one, whistle two groups of three, then match each shape. | The mic stops for review. Compare your proposed range and closing pause with your saved settings. |
| Hands | Check the labeled examples, choose **Preview hands**, then raise one or both hands. | The mirror marks each wrist, joint and fingertip. Check the gesture name and action below it. |
| Keyboard | Stop the inputs and press the displayed shortcut with the panel focused. | The local check highlights the matching command. Check global X11 conflicts in **Commands → Keyboard** with the camera running. |
| Actions | Choose **Start practice** and aim at a target. | [Confirm or cancel](live-validation.md#practice-confirming) with your actual inputs. Even a confirmed command leaves the desktop unchanged. |

Voice and whistle tests stop other inputs and leave desktop control off. Voice waits up to eight seconds for speech to start. Use Esc to stop a test. The voice test clears its result when you leave the tab. Voice commands use `timing.command_pause_ms` (320 ms by default, adjustable from 160 to 960 in 32 ms blocks).

## Hand gestures

Get the hand model in **Settings → Devices** or **Calibration → Hands**. With the camera off, Hands shows a preview box and two labeled examples. With it on, use **Show mirror** or **Hide mirror** to check [full-frame alignment](screenshots/hand-ready.png). Opening this page alone leaves a stopped camera off.

Choose **Preview hands** to enable Attentive tracking. This pauses gaze and turns off desktop commands and the mic. The illustrations update from your hand joints. They show recognized poses, capture readiness for the selected side and [the captured shape](screenshots/hand-capture.png). **End preview** resumes gaze and the alignment mirror. Leaving the tab clears the hand images. Use **Stop all** to release the camera. You can turn hand tracking off in **Commands → Hands**.

When several hands appear, Ambient estimates relative distance from palm proportions. It favors the closest hand and keeps a nearby left and right hand together. It can confuse hands at similar distances or with different actual sizes. **Side unclear** prevents a pair from matching. Test with helpers in Preview only.

The mirror shows the entire camera view, including areas outside the gaze crop. Raise your hands with your wrists in view. Left and Right refer to your own hands. If you see **Side unclear**, separate your hands and turn your palms toward the camera. The fps counter shows how often the preview receives a processed frame. If it stays low, try a smaller capture size in **Settings → Devices**. Changing resolution selects a different gaze map.

1. Compare your fingers with the [colored fingertips](screenshots/hands.png). The color key runs from thumb to little finger. Choose **Auto** to capture one hand for use on either side or both hands together. Choose **Left hand** or **Right hand** for a side-specific pose. Choose **Both hands** to wait until both appear.
2. Choose **Capture pose** and hold until the bar fills. Ambient needs at least seven stable frames spanning 0.6 seconds. The mirror freezes so you can check the joints. Choose **Retake** to try again, or name the pose, choose an action and save. The profile stores 55 distances per hand normalized to palm size. The still frame stays in memory only.
3. In **Commands → Hands**, filter by hand, origin or status. Use **Ctrl+F** to search by name or action. Select any pose to change its action or hand. Use its switch to pause an assignment. **Open palm** starts with Cancel and **Closed fist** starts off. To change a shape, capture it under the same name and choose **Replace**. **Reset pose** restores a preset. A matching recorded shape takes precedence over a preset.
4. In **Calibration → Actions**, start practice. Lower both hands, then show a gesture for the hold time, 600 ms by default. For a pair, both hands must match together. If only one should trigger an action, keep the other out of view. After a prompt, lower both hands again, look back at the target and hold your confirmation pose.

```toml
[hands]
hold_ms = 600

[hands.bindings]
Open_Palm = "cancel"
Closed_Fist = "confirm"

[hands.sides]
Closed_Fist = "right"

[hands.enabled]
Open_Palm = false  # keep the binding but disable this pose
```

The capture editor writes `[hands.poses]` and `[hands.bindings]`. For a left-only or right-only pose it also writes `[hands.sides]`. A two-hand pose stores the left measurements followed by the right ones. Existing single-hand templates work on either side.

## Spoken replies

**Calibration → Gaze** has a separate **Mute** button. By default, setup speaks local instructions and plays a tap at each successful hold, even with spoken replies and command cues off. **M** toggles both during the guide. Speech uses the selected voice and volume. Taps follow the built-in cue style at 70% of the cue volume. Install `espeak-ng` for speech and either `paplay` or `aplay` for playback. If only the player is available, taps still work. The visual instructions always remain available.

**Settings → Sound → Speech** works with the camera and microphone off. Install `espeak-ng` and either `paplay` or `aplay`. Use **Listen** to audition the system voice. For more voices choose **Neural** and **Get model** or run `ambient models get speech`. Try one of the five presets or enter any speaker ID from 0 to 903. Both engines use English pronunciation.

Spoken replies take priority over tones. By default they announce action types and outcomes without reading transcripts or window titles. A phrase can have its own reply. A confirmation prompt still describes the proposed action. Ambient uses your reply after success or in a labeled preview. Failed and cancelled actions skip it. **Reply only** speaks the configured response directly. With replies off, messages still appear on screen. The mic stays open during playback and discards input until 240 ms after the player finishes. Press the speaker icon to silence it, or use the arm shortcut to interrupt a reply and listen with the command mic. A pending confirmation keeps its original deadline. Increase **Time to confirm** under **Calibration → Voice** if you need longer.

```toml
[feedback]
voice = "silent"   # "verbal" enables replies
calibration_audio = true
engine = "system"  # or "neural"
speaker = 21
speed = 100        # 75 to 150 percent
volume = 65        # 1 to 100 percent
```

New configurations set Quiet to silent. Existing profiles inherit shared settings unless overridden. To silence an older Quiet profile, switch to Quiet and turn off spoken replies.

## Sound cues

Open **Settings → Sound → Cues**. Use the play button to hear an event even with automatic cues off. Pick a sound for each event, toggle individual events and adjust cue volume separately from speech. The main switch mutes every automatic command cue without changing the assignments. Spoken replies take priority when both apply. Cues use `paplay` or `aplay` and work without a speech engine.

If you approve commands by whistle, choose a short confirmation cue. The mic ignores input during playback. For more time, increase **Calibration → Voice → Time to confirm**.

Choose **Classic**, **Mellow**, **Wood** or **Glass** for all built-in sounds in this profile. The style leaves custom WAVs unchanged. Each picker offers nine built-in sounds and **Choose WAV…**. Choose a local uncompressed PCM WAV file up to three seconds long, mono or stereo, at 8–96 kHz. The profile stores the absolute path. Keep the file there or choose it again if it moves. Missing files silence that event and display a message in Cues. **Restore default cues** resets Base. **Use Base cues** removes the current profile’s overrides. Both preserve the main switch.

```toml
[desktop]
cues = true

[cues]
volume = 75
style = "wood"   # classic, mellow, wood or glass

[cues.sounds]
confirm = "confirm"    # Double tap
done = "armed"         # Rise
cancel = "cancel"      # Fall
preview = "tap"
error = "low"          # Low pulse
# Also available are "approval", "tick", "knock", "bounce" or an absolute WAV path.

[cues.enabled]
confirm = true
done = true
cancel = true
preview = false
error = false
```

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

**Commands → Voice** has a searchable library and a separate editor. Press **Ctrl+F** to search for words or actions. Filter by category, source or status. Select a row to edit the words, action or reply. Each switch affects one phrase in the current profile and application. To change the whole filtered list, check the match count before confirming the bulk change. Saving different words turns the original off and gives the replacement its previous switch setting. You can enable both later.

**Nicknames** lists automatic display and workspace names. Depending on the layout, try “focus the left screen”, “move this to the main screen” or “workspace research” for an i3 workspace named `2: Research`. Ambient also uses screen order, orientation, distinctive monitor names and laptop panels. It skips ambiguous names and gives saved nicknames priority. **Refresh** checks the current destinations. Live voice refreshes the list when you arm a command.

Choose **Reply only** to respond without sending desktop input. Enter up to 240 printable characters. Other actions can have a reply or use the standard feedback. All live speech uses the same arming and gaze workflow. **Calibration → Voice** tests recognition and replies without a camera.

For different commands across applications, use **Find apps** in Commands → Voice. Pick an open i3 app from the **All apps** menu, or press **+** and enter its window class. Turn a phrase off, edit its action or reply, or add one that only works here. The undo arrow restores an inherited phrase. Pick **All apps** to edit the defaults. You can simulate an app in **Calibration → Voice** with the same selector.

Live commands choose the application automatically from the window under your gaze at speech onset. They use the X11 window class, so two windows with the same class share phrases. Look well inside a single window. When no class can be determined, the default phrases apply. The editor selection never directs live actions. The active profile still controls all permissions and confirmation rules. You can also make separate profiles such as Reading and Editor.

### Custom voice actions

Under **System**, choose **Send hotkey** and select **Record**. Press the keys together or type a combination such as `Ctrl+Shift+S`, `Super+Return` or `Ctrl++`. For a desktop-reserved shortcut, type the key names instead. The target i3 window must be focused both when the command is proposed and when you confirm. Release your keys and mouse buttons before the shortcut is sent. X11 and desktop shortcut grabs still apply.

**Launch application** can open an installed desktop entry through `gtk-launch` or `gio`. You can also type an executable followed by optional arguments. Quote paths that contain spaces. Ambient passes an argument list directly to the program. Shell expansion is available in a **Custom code** action.

For **Run shell snippet** or **Run Python snippet**, enter up to 16,384 characters of trusted code. These run with your user permissions through `/bin/sh` or Ambient’s Python interpreter. Code and arguments are saved in plain text in your configuration. Avoid secrets and review any imported profile. The program runs independently after launch. Ambient reports dispatch and discards its output. Stopping the mic or leaving Control does not stop a launched process.

**Calibration → Voice**, Preview and confirmation practice never run these actions. In Control, look back at your target and use the confirmation shortcut, button or an [allowed confirmation input](#approving-sensitive-actions). This still applies if you turn off **Confirm spoken commands**. Only the saved effect runs. Speech selects a phrase and never supplies program arguments or code.

### Example configuration

The following example assumes a `center` output. Leave out the output nickname if you use different names. The launch and snippet examples assume Firefox and `notify-send` are installed.

```toml
[vocabulary.phrases]
"take five" = "pause"
"hello there" = "reply"
"save a copy" = ["hotkey", "Ctrl+Shift+S"]
"open browser" = ["launch", "firefox --new-window"]
"show reminder" = ["shell", "notify-send 'Take a break'"]
"show the date" = ["python", "from datetime import date\nimport subprocess\nsubprocess.run(['notify-send', str(date.today())])"]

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
| Preferences, app classes, phrases, code, replies, sound paths and pose measurements | `~/.config/ambient/config.toml` |
| First-use tour completion | `~/.local/share/ambient/tour-complete` |
| Fitted gaze maps, numeric checks and the last map used for each camera setup | `~/.local/share/ambient/calibration/` |
| Downloaded models | `~/.cache/ambient/models/` |
| Application menu entry | `~/.local/share/applications/ambient.desktop` |
| Local command socket | `$XDG_RUNTIME_DIR/ambient-<uid>/desktop.sock` |

XDG configuration, data and cache locations are respected. `AMBIENT_MODELS` overrides the model directory. The socket uses a private user directory in the temporary directory if the runtime variable is absent. Files for separate camera identifiers, delivered resolutions, framing choices, display geometries and config paths coexist. With the camera off, hover or focus a display in **Workspace** to see the saved checks. Ambient looks up the last matching map for this preview. Live tracking checks the actual camera and delivered resolution again. Older maps show hit counts until you save fresh checks. **Remove map** deletes the selected calibration. Changing the desk position does not automatically invalidate it.

`ambient config defaults` prints the shared schema and ranges. Some entries are for the [offline lab](../bench/README.md) alone. The desktop uses fitted coordinates regardless of `centers`, `radius_deg` or `margin_deg`. It always verifies window identity for window-specific actions. Open listening, wake words, QR context changes and agent approvals remain lab features. Leave `feedback.target` at `"os"` for desktop commands.
