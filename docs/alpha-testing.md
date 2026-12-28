# Ambient 0.4.0a1 · Alpha test guide

This build is for hands-on testing on Linux with X11 and i3. Start with a disposable editor and keep **Stop all** within reach. Leave typing and closing locked. Check the [screenshots](screenshots/README.md) if a control is hard to find.

## Changes since 0.3.0a5

- **Workspace → 3D scene** draws your connected display arrangement without starting the camera or downloading a model. Select a display to inspect its checks. With the camera running, try **Follow head**.
- **Full frame** and the **Depth** controls in Gaze and Hands share an optional local depth estimator. Focus on a subject, compare **Color** with **Depth**, then rotate the reconstructed scene in **Splats**.
- **Live** updates the depth map up to twice per second. Pause to inspect a frame. This first 0.4 alpha estimates relative depth only. See the [research notes and CPU measurements](research/scene-depth.md).

Existing profiles and gaze maps still load. Older maps can show an aggregate score. Start the camera once to identify an older map if necessary. Save fresh checks to see individual targets. Review any saved custom actions before using Control.

## Install, update and remove

Use the 0.4.0a1 checkout or matching release files. If you have both packages and `SHA256SUMS`, run `sha256sum --check SHA256SUMS` in their directory. From a checkout or unpacked source archive, run `bash install.sh` with uv available. It installs a per-user Python 3.12 tool, menu entry and verified 3.8 MB face model. Use `--no-models` or `--no-launcher` to skip either step. For a wheel, install it in a Python 3.12 environment with `python -m pip install ./ambient_local-0.4.0a1-py3-none-any.whl` and open `ambient`. The wheel leaves downloads and menu setup to you.

- Use the printed executable path if `ambient` is outside your PATH. Check `ambient --version` and `ambient doctor`. The readable report leaves sensors off. Scripts can use `ambient doctor --json`. A readable camera node still needs a live mirror check.
- For Qt launch errors, check the named XCB library, OpenGL and your X11 session. Window commands need i3 and i3-msg. Audio input needs PortAudio. Wayland desktop control is unsupported.
- A failed model or menu step can leave the app installed. Retry with `ambient models get gaze` or `ambient launcher install`. For changed files, use `ambient models check gaze`, move the flagged files aside and retry. Verified files are reused. Check [storage paths](configuration.md#storage-and-advanced-settings) before moving anything.
- Quit Ambient before resetting it. Run `./install.sh --clear-config` to remove the active configuration and replay the tour at next launch. Saved calibration maps remain. Use `--clear-cache` to remove Ambient’s XDG cache, including cached models. Add `--no-models` to skip downloading the face model again.
- Quit before updating. Run the installer again from the new source. If a configuration edit fails validation, correct the file with help from `ambient config check` and choose **Reload from disk**.
- For a tool install, run `ambient launcher remove` if you installed a launcher, then `uv tool uninstall ambient-local`. For a virtual environment use `python -m pip uninstall ambient-local` there. Preferences, maps and downloaded models remain separate.

## Try the scene previews

Use **Preview** with the mic off. The [scene controls](configuration.md#3d-scene-and-camera-depth) also work before you save a gaze map.

| Try | Expected result |
| --- | --- |
| Open **Workspace → 3D scene** with inputs off. Drag, use arrows, zoom, resize, switch to **Depth**, then press Home. | The desk reflects your outputs and their relative positions. Moving a view keeps the selected display aligned. Home restores the angles and zoom. Both inputs stay off. |
| Hover and click a display. Move away. Press Space with the view focused. | Clicking pins the details. Saved checks show rings and estimated points when available. Space cycles through outputs. |
| Choose **Get depth model** and dismiss the prompt. Try again and approve. | Dismissal leaves the files untouched. The 27.3 MB download starts only on approval. The desk works offline while the model is missing. Verify with `ambient models check depth`. |
| Start the camera separately. Open the desk and switch on **Follow head**. Move, blink, leave the frame, then return. | The view follows gently, ignores short blinks and recenters after tracking loss. The gaze ring, if calibrated, stays on its projected display. Dragging ends follow mode. |
| Try **Full frame**. Click a near and a far layer. Switch between **Depth**, **Color** and **Splats**, then choose **New frame**. | The first two views use the same mirrored image. The selected layer stays bright in all three. Dragging rotates the splats. A new frame clears the selection. |
| Set **Close** in Gaze. In the mirror, choose **Depth → Live**, then **Pause**. Switch windows while Live is on. | The image stays cropped. Try **Eyes** once paused. Live stops when the panel loses focus. One pending update can finish. Compare the tracking rate with and without Live. |
| Open **Hands → Preview hands → Depth**. Try either palm. Capture a pose, inspect it, press Esc and retake. | The full hand image appears even with Close selected. A frozen pose has no Live or New frame button. It remains frozen when you return. |
| Switch pages while loading, try a desktop shortcut in the scene and stop capture during estimation. | No action is sent. Leaving the scene clears it. Stop releases the camera. A late picture cannot reopen the preview. |

For a depth issue, include the input view, framing, mode, lighting, camera rate and whether the problem occurs on a still or live frame. Describe the result without sharing a private camera image.

## Try the attention steps

Try one row at a time. For the first pass use Base. Run the voice and whistle checks before starting gaze because those tests stop other inputs. Adding an input never grants Control. A fresh launch starts with both inputs off.

| Try | Expected result |
| --- | --- |
| Launch from a second display, hide the panel and restore it. Try a portrait display and an ultrawide one. | i3 floats the panel on the focused display at half its width and height. Check that there’s no titlebar. Drag the page heading, resize from an edge or corner, then hide and restore. Check that the position and size hold and that you can reach every control. |
| With inputs off, choose **Setup tour → Try demo**. Choose **Point**, wait for the mint ring, press Enter and then Esc. Repeat with Enter twice. | The first move cancels. The second moves only the example pointer. The real pointer stays put. Camera, mic and Control stay off. |
| Choose **Set up gaze**. Continue with or without a webcam. Use Back, another sidebar button, Resume and Finish. Replay from **Settings → Appearance** and skip halfway through. | The prompt follows the camera, eye markers, grades and practice. Use **Show steps** or **Show grades** on a short panel. Finish returns to Devices with the camera off, Gaze without a usable calibration or Workspace when ready. Skip leaves the current page open. |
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
| Choose **Calibration → Hands → Preview hands**. Hold still, move one finger, then sweep both hands across the frame. Resize the panel. Lower one hand and then both. | The mirror shows the full frame, with joints over each hand and colored dots on the fingertips. Each hand should move smoothly and disappear as it leaves view. Check the reported fps. The mic and Control stay off. |
| Capture a pose with one hand and one with both. Try **Retake**, then save. End preview and try **Stop all**. | The bar takes at least 0.6 seconds to fill. The image and joints freeze together. Retake resumes the mirror. End preview clears the image and resumes gaze. Stop all releases the camera. |
| In **Commands → Hands**, set Open palm to Confirm, choose one side, disable it and re-enable it. Try replacing and resetting a preset. | A recorded shape can take precedence over a preset. Neither half triggers a two-hand action. Lower both hands after a prompt, then hold the assigned pose. The wrong hand, disabled pose and a fleeting palm should do nothing. |
| Hide with Ctrl+H. Drag the dotted grip across displays. Expand, restore and hide again. Restart with `ambient desktop --compact`. | The panel stays in bounds, remembers its location for this profile and leaves the editor focused. Try the bottom edge, a portrait monitor and Icons only. |
| If ready, enable **Control** for one pointer move in the disposable window. | Base keyboard shortcuts may act immediately. The Careful profile requires confirmation for routine actions. Direct whistled actions ask by default. |

**Optional approval test.** Leave typing and closing off. Use a disposable app and a harmless shortcut such as Select all. Map one pose and one whistle to Confirm. Enable one approval switch in **Settings → Safety**, return to Control and start **Voice + whistles**. After the prompt, try the other input first. Only the enabled one should approve the command. Repeat with the permissions swapped. Switch back to Preview and turn off both permissions. If you change windows before confirming, the command should cancel.

**Back out in stages.** Ctrl+Alt+Esc cancels a request. Ctrl+Alt+M releases the mic. Ctrl+Alt+R revokes Control and leaves continuous inputs started outside practice running. Ctrl+Alt+P stops both inputs. Check **Commands → Keyboard** for conflicts or use the dock. Use Ctrl+Q while Ambient has focus to quit. Relaunch and verify that Control stays off.

## What to report

Stop testing and flag any unexpected desktop action, wrong target, capture after Stop, or loss of the exit controls. For each issue include the version, display layout, profile, input combination, precise steps, expected and observed outcome, and whether it repeats. Separate a missed command from an incorrect one. Mention any point where you had to look away or could not tell whether the mic was on.

For gaze issues, include the calibration pass, any skipped head movements, close pair scores, smoothing, hold time, estimated frame rate and whether the problem occurred at an outer edge, seam or gap. Compare the same targets in two rounds of **Practice pointing**. Report wrong, missed and repeated activations separately for each input.

For hand issues, compare **Settings → Devices → Tracking rate** with the fps shown in the hand mirror. Include the camera resolution and number of visible hands. Tell us whether the camera image stuttered, the joints jumped or lagged, or only the gesture name changed. For the tour, tell us which instruction first left you unsure what to do next.

Real camera accuracy, room noise, echo and gesture reliability need testing at your desk. No recordings are required. Review diagnostics for personal paths before sharing. Omit transcripts, camera frames, screenshots of private work and calibration files.
