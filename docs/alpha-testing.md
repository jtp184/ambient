# Ambient 0.4.0a4 · Alpha test guide

This build is for hands-on testing on Linux with X11 and i3. Start with a disposable editor and keep **Stop all** within reach. Leave typing and closing locked. Check the [screenshots](screenshots/README.md) if a control is hard to find.

## Changes since 0.4.0a3

- **First-run setup** replaces the tour. Choose devices, models, workspace nicknames and a speaking voice, then open the calibration tab you want.
- **Workspace** switches between Monitors and a full camera mirror. Check the eye and hand overlays, the gaze inset and the live microphone spectrum. The 3D scene and its model are gone. Face and palm selection still use estimated distance.
- **Gaze** separates first calibration from saved results and response settings. Scores remain visible with the camera off. Spoken instructions include head-position corrections and progress cues.
- **Steadiness** adapts to recent noise and the camera frame rate during small movements. Compare [the test results](live-validation.md#repeatable-filter-checks) with your observations at a real desk.

Existing profiles and gaze maps still load. Older maps can show an aggregate score. Start the camera once to identify an older map if necessary. Save fresh checks to see individual targets. Review any saved custom actions before using Control.

## Install, update and remove

Use the 0.4.0a4 checkout or matching release files. If you have both packages and `SHA256SUMS`, run `sha256sum --check SHA256SUMS` in their directory. From a checkout or unpacked source archive, run `bash install.sh` with uv available. It installs a per-user Python 3.12 tool and a menu entry. Choose models in setup or add `--gaze-model` to prefetch the 3.8 MB face model. Use `--no-launcher` to skip the menu entry. For a wheel, install it in a Python 3.12 environment with `python -m pip install ./ambient_local-0.4.0a4-py3-none-any.whl` and open `ambient`. The wheel leaves downloads and menu setup to you.

- Use the printed executable path if `ambient` is outside your PATH. Check `ambient --version` and `ambient doctor`. The readable report leaves sensors off. Scripts can use `ambient doctor --json`. A readable camera node still needs a live mirror check.
- For Qt launch errors, check the named XCB library, OpenGL and your X11 session. Window commands need i3 and i3-msg. Audio input needs PortAudio. Wayland desktop control is unsupported.
- A failed model or menu step can leave the app installed. Retry with `ambient models get gaze` or `ambient launcher install`. For changed files, use `ambient models check gaze`, move the flagged files aside and retry. Verified files are reused. Check [storage paths](configuration.md#storage-and-advanced-settings) before moving anything.
- Quit Ambient before resetting it. Run `./install.sh --clear-config` to remove the active configuration and open the wizard at next launch. Saved calibration maps remain. Use `--clear-cache` to remove Ambient’s XDG cache, including cached models.
- Quit before updating. Run the installer again from the new source. If a configuration edit fails validation, correct the file with help from `ambient config check` and choose **Reload from disk**.
- For a tool install, run `ambient launcher remove` if you installed a launcher, then `uv tool uninstall ambient-local`. For a virtual environment use `python -m pip uninstall ambient-local` there. Preferences, maps and downloaded models remain separate.

## Check setup and Workspace

Start in Preview. Existing users can open **Settings → Devices → Setup wizard** with both inputs off. Try the [setup and Workspace views](screenshots/README.md) in a short window as well as a large one.

| Try | Expected result |
| --- | --- |
| Pick a camera and capture size. Refresh microphones, choose one and check the displays. | Device selections persist. Neither capture indicator turns on. |
| Start a model download, cancel it and choose a different model. Go forward and back. | Only the selected model downloads. Progress remains visible while you continue. |
| Give workspace 3 a nickname. Pick a speaker and choose **Listen**. | The new phrase appears in Commands. The sample uses the chosen voice. Speech recognition remains off. |
| Pick Keyboard and choose **Open calibration**. Quit and relaunch. Try **Skip setup** from the reopened wizard. | Keyboard opens in Preview. Later launches and Skip open Workspace with inputs off. |
| Switch from **Monitors** to **Camera** before starting the camera. Then start it from the top bar. | The toggle alone opens no input. Starting shows a full mirror, even before calibration. The brackets follow both eyes. |
| Try **Close** framing. Enable hands and hold a palm near the edge. Look at each display. | Eye brackets follow the correct crop, joints stay on the mirrored hand, and a calibrated point appears in the inset. |
| Start **Whistles only**. Whistle a steady pitch, then a pattern. Try armed voice input and a spoken reply. | Bars move from low to high frequencies. A strong pitch shows Hz. Voice activity turns the bars amber. Playback pauses them. |
| Switch views mid-pattern, minimize and restore, then stop both devices. | Toggling leaves recognition and control permissions alone. Hidden views clear the preview. Stopped inputs show no stale image or spectrum. |
| With no map, open **Calibration → Gaze**. Save a run, stop the camera and relaunch. | **Calibrate Gaze** gives way to **Saved gaze accuracy** and **Gaze response**. Only **Remove map** works among the map actions with the camera off. Choose **Keep** to cancel. |
| Start **New Calibration**, overshoot a turn and correct it. Try Backspace after a progress cue. Exit with Esc. | The spoken correction matches the sustained hint. Progress cues happen once. Canceling retains the previous map. |

## Try the attention steps

Try one row at a time. For the first pass use Base. Run the voice and whistle checks before starting gaze because those tests stop other inputs. Adding an input never grants Control. A fresh launch starts with both inputs off.

| Try | Expected result |
| --- | --- |
| Launch from a second display, hide the panel and restore it. Try a portrait display and an ultrawide one. | i3 floats the panel on the focused display at half its width and height. Check that there’s no titlebar. Drag the page heading, resize from an edge or corner, then hide and restore. Check that the position and size hold and that you can reach every control. |
| Open **Calibration → Keyboard** and press Ctrl+Alt+G while Ambient is active. | Move pointer lights up. Change the modifiers in **Commands → Keyboard** if the key is taken. |
| In **Commands → Voice**, add “hello there” with **Reply only** and “Good afternoon.” In a second profile, edit “move pointer here” to say “aim there”. | Test each in **Calibration → Voice**. Wait for **Speak now**. Check the transcript and action. Try **Listen** on the reply. The original wording stays available but switched off in the second profile. Switch it back on to use both. |
| Open two apps in i3. Choose **Commands → Voice → Find apps** and select one. Disable “focus here” just for that app. | Compare the same phrase for each app in **Calibration → Voice**. Later, with the camera running in Preview, look well inside each window before saying it. Only the selected app should ignore it. Use the undo arrow to restore the inherited rule. |
| Filter **Commands → Voice** for Media. Change one phrase and use the filter to check its state. Try **Nicknames** with two displays and named workspaces. | The list keeps its place. A saved nickname overrides detection. Compare automatic names before and after renaming a workspace. |
| Record a harmless hotkey or save a harmless test action. | Check the phrase in **Calibration → Voice**. No effect runs. In Control, check that an assigned whistle and pose cannot approve it with the new permissions off. Cancel with Esc. |
| Choose **Calibration → Whistles → Start calibration**. Try two groups of three notes with a faint tail, then a continuous pitch change, then distinct releases. Repeat in Quick notes. | Louder notes have taller, brighter bars. Clear releases leave gaps. A continuous whistle or uncertain pitch alone cannot count as a gap. Check the suggested closing pause. Only Save changes settings. |
| Start the camera. Run [gaze calibration](live-validation.md) with local speech enabled. Press M halfway through and use Unmute. Repeat with an existing map. | Follow one moving light through the whole layout. Each successful hold closes the ring and taps once, including the last. M silences both instructions and taps. On-screen instructions remain. Check the monitor directions, head turns and close shifts. Save or keep the previous map. |
| Try P, Backspace, Space and a blink partway through a hold. | A blink interrupts a hold. Pause suspends guidance, resume repeats the current instruction. Enter accepts a difficult angle and Space skips the remaining head movements. |
| With a helper in view in Preview, change which face is nearer and blink. Repeat with two palms at different distances. | Check the eye markers and hand illustrations. The nearest clear subject should win. A switch interrupts a hold. A blink should never select a farther face while the near face is detected. Ambiguous same-side hands should withhold a gesture. |
| Stop capture. Hover over each display in Workspace, then restart the camera and try **Calibration → Gaze → Practice pointing**. | The saved checks appear only while idle. Aim for the marked square. The marker shows amber brackets, a closing mint ring, then a full ring. Tracking loss briefly shows a red cross. No command can use that lost point. |
| In Preview, hold still, sweep between nearby targets and across displays, stop, reverse direction and blink. Compare **Calibration → Gaze → Smoothing** at 0 and 140 ms. | With smoothing on, the ring glides and dims on fast moves. It brightens as it settles. A blink clears prediction. The ring cannot complete a hold on its own. |
| Check Workspace in Preview, then choose **Calibration → Actions → Start practice**. Choose Point, look and press Enter. Look back and press Enter again. Repeat with Esc, a long wait or a different target. | Workspace shows tracking without rehearsal buttons. The first request confirms in Preview. The others cancel or expire. The desktop stays unchanged. Use Lens then G on Window displays. Leaving the tab ends practice. |
| In Actions practice, try **One command** with “point here”. Then use the mic button in the bottom bar for continuous voice and arm with Ctrl+Alt+Space. | After **Speak now**, gaze at speech onset selects the target. The first mic session ends before confirmation. The second stays open until you stop it or leave practice. |
| In **Settings → Sound → Cues**, preview the same event with Classic, Mellow, Wood and Glass. Try a short PCM WAV, mute one event and switch profiles. | Previews work with automatic cues off. WAVs retain their timbre. Settings persist. Spoken replies take priority. Playback pauses recognition. Restore default cues returns to Classic. |
| In **Calibration → Voice**, adjust the time to speak, pause and confirm. | Reopen the pane and check all three values. Time to confirm also applies to gestures, keys and whistles. |
| In **Commands → Whistles**, choose a mode with melodies. Open **New melody**, enter Up and Down and assign Move pointer. Whistle it in Preview, then try an unassigned tune. | The command list shows which patterns are active and which ask for confirmation. The last match distinguishes a preview from an unassigned tune. **Assign** loads the missing tune into the editor. |
| In **Commands → Whistles**, assign Rise to Move pointer and Fall to Confirm. [Enable live whistles](whistles.md) and choose **Whistles only** in the bottom bar. Enter confirmation practice again. | On a Pointer display, whistle up, pause, wait for the prompt, then whistle down. The second gesture confirms. A lone Fall does nothing. Change targets before repeating Fall to test cancellation. |
| Visit **Calibration → Hands** with the camera off, then on. Show and hide the mirror. Choose **Preview hands**. Try an open palm and a new shape. Resize the panel. | With the camera off, the preview box stays idle. When on, the mirror shows the full frame. During preview the illustrations follow the joints and identify recognized or capturable poses. Check the reported fps. The mic and Control stay off. |
| Capture a pose with one hand and one with both. Try **Retake**, then save. End preview and try **Stop all**. | The bar takes at least 0.6 seconds to fill. The image and joints freeze together. Retake resumes the mirror. End preview clears the joints and resumes the alignment mirror and gaze. Stop all releases the camera. |
| In **Commands → Hands**, set Open palm to Confirm, choose one side, disable it and re-enable it. Try replacing and resetting a preset. | A recorded shape can take precedence over a preset. Neither half triggers a two-hand action. Lower both hands after a prompt, then hold the assigned pose. The wrong hand, disabled pose and a fleeting palm should do nothing. |
| Hide with Ctrl+H. Drag the dotted grip across displays. Expand, restore and hide again. Restart with `ambient desktop --compact`. | The panel stays in bounds, remembers its location for this profile and leaves the editor focused. Try the bottom edge, a portrait monitor and Icons only. |
| If ready, enable **Control** for one pointer move in the disposable window. | Base keyboard shortcuts may act immediately. The Careful profile requires confirmation for routine actions. Direct whistled actions ask by default. |

**Optional approval test.** Leave typing and closing off. Use a disposable app and a harmless shortcut such as Select all. Map one pose and one whistle to Confirm. Enable one approval switch in **Settings → Safety**, return to Control and start **Voice + whistles**. After the prompt, try the other input first. Only the enabled one should approve the command. Repeat with the permissions swapped. Switch back to Preview and turn off both permissions. If you change windows before confirming, the command should cancel.

**Back out in stages.** Ctrl+Alt+Esc cancels a request. Ctrl+Alt+M releases the mic. Ctrl+Alt+R revokes Control and leaves continuous inputs started outside practice running. Ctrl+Alt+P stops both inputs. Check **Commands → Keyboard** for conflicts or use the dock. Use Ctrl+Q while Ambient has focus to quit. Relaunch and verify that Control stays off.

## What to report

Stop testing and flag any unexpected desktop action, wrong target, capture after Stop, or loss of the exit controls. For each issue include the version, display layout, profile, input combination, precise steps, expected and observed outcome, and whether it repeats. Separate a missed command from an incorrect one. Mention any point where you had to look away or could not tell whether the mic was on.

For gaze issues, include the calibration pass, any skipped head movements, close pair scores, smoothing, hold time, estimated frame rate and whether the problem occurred at an outer edge, seam or gap. Compare the same targets in two rounds of **Practice pointing**. Report wrong, missed and repeated activations separately for each input.

For hand issues, compare **Settings → Devices → Tracking rate** with the fps shown in the hand mirror. Include the camera resolution and number of visible hands. Tell us whether the camera image stuttered, the joints jumped or lagged, or only the gesture name changed. For first-run setup, tell us which step first left you unsure what to do next.

Real camera accuracy, room noise, echo and gesture reliability need testing at your desk. No recordings are required. Review diagnostics for personal paths before sharing. Omit transcripts, camera frames, screenshots of private work and calibration files.
