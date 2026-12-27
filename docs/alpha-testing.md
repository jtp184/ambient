# Ambient 0.3.0a4 · Alpha test guide

This build is for hands-on testing on Linux with X11 and i3. Start with a disposable editor and keep **Stop all** within reach. Leave typing and closing locked. Check the [screenshots](screenshots/README.md) if a control is hard to find.

## Changes since alpha 3

- The tour opens the actual panes. The panel floats on i3 and starts at one quarter of the focused display’s area. Camera controls are beside **Hide panel**.
- Gaze calibration shows a completed hold before moving on. The same marker appears in Workspace, practice, the lens and on the desktop. Hover over an idle display to inspect saved checks.
- Whistle timing accepts changing pitches. The pitch plots show volume through the gaps. **Commands → Whistles** pairs shapes with actions and shows the last match.
- Hand presets can be reassigned, switched off or re-recorded. Open palm now uses the same hold and release timing as every other pose.
- **Settings → Sound** has separate Speech and Cues tabs. Command timing is in **Calibration → Voice**. **Settings → Safety** includes two independent approval permissions, both off by default.

Existing profiles and gaze maps still load. Older maps can show an aggregate score. Start the camera once to identify an older map if necessary. Save fresh checks to see individual targets. Review any saved custom actions before using Control.

## Install, update and remove

If you have the release files, run `sha256sum --check SHA256SUMS` in their directory. From a checkout or unpacked source archive, run `bash install.sh` with uv available. It installs a per-user Python 3.12 tool, menu entry and verified 3.8 MB face model. Use `--no-models` or `--no-launcher` to skip either step. For a wheel, install it in a Python 3.12 environment with `python -m pip install ./ambient_local-0.3.0a4-py3-none-any.whl` and open `ambient`. The wheel leaves downloads and menu setup to you.

- Use the printed executable path if `ambient` is outside your PATH. Check `ambient --version` and `ambient doctor`. The readable report leaves sensors off. Scripts can use `ambient doctor --json`. A readable camera node still needs a live mirror check.
- For Qt launch errors, check the named XCB library, OpenGL and your X11 session. Window commands need i3 and i3-msg. Audio input needs PortAudio. Wayland desktop control is unsupported.
- A failed model or menu step can leave the app installed. Retry with `ambient models get gaze` or `ambient launcher install`. For changed files, use `ambient models check gaze`, move the flagged files aside and retry. Verified files are reused. Check [storage paths](configuration.md#storage-and-advanced-settings) before moving anything.
- Quit Ambient before resetting it. Run `./install.sh --clear-config` to remove the active configuration and replay the tour at next launch. Saved calibration maps remain. Use `--clear-cache` to remove Ambient’s XDG cache, including cached models. Add `--no-models` to skip downloading the face model again.
- Quit before updating. Run the installer again from the new source. If a configuration edit fails validation, correct the file with help from `ambient config check` and choose **Reload from disk**.
- For a tool install, run `ambient launcher remove` if you installed a launcher, then `uv tool uninstall ambient-local`. For a virtual environment use `python -m pip uninstall ambient-local` there. Preferences, maps and downloaded models remain separate.

## Try the attention steps

Try one row at a time. For the first pass use Base. Run the voice and whistle checks before starting gaze because those tests stop other inputs. Adding an input never grants Control. A fresh launch starts with both inputs off.

| Try | Expected result |
| --- | --- |
| Launch from a second display, hide the panel and restore it. Try a portrait display and an ultrawide one. | i3 floats the panel on the focused display at half its width and height. Check that there’s no titlebar. Drag the page heading, resize from an edge or corner, then hide and restore. Check that the position and size hold and that you can reach every control. |
| Choose **Settings → Appearance → Replay tour**. Use Next, Back, another sidebar button, Resume, then Finish. Replay and skip halfway through. | The tour visits Devices, Workspace, Gaze, Actions, Voice commands and Safety. Finish returns to Devices. Skip leaves you on the current page. No device, model download or Control starts on its own. |
| Open **Calibration → Keyboard** and press Ctrl+Alt+G while Ambient is active. | Move pointer lights up. Change the modifiers in **Commands → Keyboard** if the key is taken. |
| In **Commands → Voice**, add “hello there” with **Reply only** and “Good afternoon.” In a second profile, edit “move pointer here” to say “aim there”. | Test each in **Calibration → Voice**. Wait for **Speak now**. Check the transcript and action. Try **Listen** on the reply. The original wording stays available but switched off in the second profile. Switch it back on to use both. |
| Open two apps in i3. Choose **Commands → Voice → Find apps** and select one. Disable “focus here” just for that app. | Compare the same phrase for each app in **Calibration → Voice**. Later, with the camera running in Preview, look well inside each window before saying it. Only the selected app should ignore it. Use the undo arrow to restore the inherited rule. |
| Filter **Commands → Voice** for Media. Change one phrase and use the filter to check its state. Try **Nicknames** with two displays and named workspaces. | The list keeps its place. A saved nickname overrides detection. Compare automatic names before and after renaming a workspace. |
| Record a harmless hotkey or save a harmless test action. | Check the phrase in **Calibration → Voice**. No effect runs. In Control, check that an assigned whistle and pose cannot approve it with the new permissions off. Cancel with Esc. |
| Choose **Calibration → Whistles → Start calibration**. Change the pitch within and between the two groups of three notes. Try a noisy gap, then a quiet one. | During Pauses, distinct releases count even when pitch changes. The volume strip darkens in quiet gaps. Match the highlighted shapes, review and save. Only Save changes the settings. |
| Choose **Start camera** in the top bar. Run a [gaze calibration](live-validation.md) twice, including once with a saved map. Try P, Backspace, Space and a blink midway through a hold. | The mint ring finishes at the old target before the new target appears, including the last check on each screen. A blink interrupts a hold. If a head turn stays amber, press Enter to use the pose. Save or keep the previous map. |
| Stop capture. Hover over each display in Workspace, then restart the camera and try **Calibration → Gaze → Practice pointing**. | The saved checks appear only while idle. Aim for the marked square. The marker shows amber brackets, a closing mint ring, then a full ring. Tracking loss briefly shows a red cross. No command can use that lost point. |
| Check Workspace in Preview, then choose **Calibration → Actions → Start practice**. Choose Point, look and press Enter. Look back and press Enter again. Repeat with Esc, a long wait or a different target. | Workspace shows tracking without rehearsal buttons. The first request confirms in Preview. The others cancel or expire. The desktop stays unchanged. Use Lens then G on Window displays. Leaving the tab ends practice. |
| In Actions practice, try **One command** with “point here”. Then use the mic button in the bottom bar for continuous voice and arm with Ctrl+Alt+Space. | After **Speak now**, gaze at speech onset selects the target. The first mic session ends before confirmation. The second stays open until you stop it or leave practice. |
| In **Settings → Sound → Cues**, leave cues off, preview sounds and choose a short PCM WAV. Enable cues and mute one event. Try **Speech → Spoken replies**, then switch profiles. | Previews work while muted. The event switches and volume persist. Spoken replies take priority. Playback pauses recognition. Use Reset to restore the profile’s sounds. |
| In **Calibration → Voice**, adjust the time to speak, pause and confirm. | Reopen the pane and check all three values. Time to confirm also applies to gestures, keys and whistles. |
| In **Commands → Whistles**, choose a mode with melodies. Open **New melody**, enter Up and Down and assign Move pointer. Whistle it in Preview, then try an unassigned tune. | The command list shows which patterns are active and which ask for confirmation. The last match distinguishes a preview from an unassigned tune. **Assign** loads the missing tune into the editor. |
| In **Commands → Whistles**, assign Rise to Move pointer and Fall to Confirm. [Enable live whistles](whistles.md) and choose **Whistles only** in the bottom bar. Enter confirmation practice again. | On a Pointer display, whistle up, pause, wait for the prompt, then whistle down. The second gesture confirms. A lone Fall does nothing. Change targets before repeating Fall to test cancellation. |
| In **Calibration → Hands**, capture a pose with one hand and one with both. In **Commands → Hands**, set Open palm to Confirm, choose one side, disable it and re-enable it. Try replacing and resetting a preset. | A recorded shape can take precedence over a preset. Neither half triggers a two-hand action. Lower both hands after a prompt, then hold the assigned pose. The wrong hand, disabled pose and a fleeting palm should do nothing. |
| Hide with Ctrl+H. Drag the dotted grip across displays. Expand, restore and hide again. Restart with `ambient desktop --compact`. | The panel stays in bounds, remembers its location for this profile and leaves the editor focused. Try the bottom edge, a portrait monitor and Icons only. |
| If ready, enable **Control** for one pointer move in the disposable window. | Base keyboard shortcuts may act immediately. The Careful profile requires confirmation for routine actions. Direct whistled actions ask by default. |

**Optional approval test.** Leave typing and closing off. Use a disposable app and a harmless shortcut such as Select all. Map one pose and one whistle to Confirm. Enable one approval switch in **Settings → Safety**, return to Control and start **Voice + whistles**. After the prompt, try the other input first. Only the enabled one should approve the command. Repeat with the permissions swapped. Switch back to Preview and turn off both permissions. If you change windows before confirming, the command should cancel.

**Back out in stages.** Ctrl+Alt+Esc cancels a request. Ctrl+Alt+M releases the mic. Ctrl+Alt+R revokes Control and leaves continuous inputs started outside practice running. Ctrl+Alt+P stops both inputs. Check **Commands → Keyboard** for conflicts or use the dock. Use Ctrl+Q while Ambient has focus to quit. Relaunch and verify that Control stays off.

## What to report

Stop testing and flag any unexpected desktop action, wrong target, capture after Stop, or loss of the exit controls. For each issue include the version, display layout, profile, input combination, precise steps, expected and observed outcome, and whether it repeats. Separate a missed command from an incorrect one. Mention any point where you had to look away or could not tell whether the mic was on.

For gaze issues, include the calibration pass, any skipped head movements, close pair scores, smoothing, hold time, estimated frame rate and whether the problem occurred at an outer edge, seam or gap. Compare the same targets in two rounds of **Practice pointing**. Report wrong, missed and repeated activations separately for each input.

Real camera accuracy, room noise, echo and gesture reliability need testing at your desk. No recordings are required. Review diagnostics for personal paths before sharing. Omit transcripts, camera frames, screenshots of private work and calibration files.
