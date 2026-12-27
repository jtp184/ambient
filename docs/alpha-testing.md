# Ambient 0.3.0a3 · Alpha test guide

This build is for hands-on testing on Linux with X11 and i3. Start with a disposable editor and keep **Stop all** within reach. Leave typing and closing locked. Check the [screenshots](screenshots/README.md) if a control is hard to find.

## Changes since alpha 1

The panel now stays centered on ultrawide screens. Tracking filters small movements and checks a jump before switching displays. The ring stays solid. Calibration brings together gaze, voice, whistles, hand poses and keyboard checks. Commands now includes an editable voice vocabulary, optional replies, gesture bindings and whistle confirmations. The draft editor has been removed. Existing `[notes]` settings are ignored. Custom speech and profiles carry over. Recheck your calibration before trying Control.

## Changes since alpha 2

New gaze maps use the detailed pass. Existing maps still load. Whistle calibration checks pitch, timing and shapes before saving. Voice and gesture libraries have filters and separate editors. Review any custom code in your profile before enabling Control. Closed fist and open palm are the two built-in hand poses. Record other shapes yourself.

## Install, update and remove

If you have the release files, run `sha256sum --check SHA256SUMS` in their directory. From a checkout or unpacked source archive, run `bash install.sh` with uv available. It installs a per-user Python 3.12 tool, menu entry and verified 3.8 MB face model. Use `--no-models` or `--no-launcher` to skip either step. For a wheel, install it in a Python 3.12 environment with `python -m pip install ./ambient_local-0.3.0a3-py3-none-any.whl` and open `ambient`. The wheel leaves downloads and menu setup to you.

- Use the printed executable path if `ambient` is outside your PATH. Check `ambient --version` and `ambient doctor`. The readable report leaves sensors off. Scripts can use `ambient doctor --json`. A readable camera node still needs a live mirror check.
- For Qt launch errors, check the named XCB library, OpenGL and your X11 session. Window commands need i3 and i3-msg. Audio input needs PortAudio. Wayland desktop control is unsupported.
- A failed model or menu step can leave the app installed. Retry with `ambient models get gaze` or `ambient launcher install`. For changed files, use `ambient models check gaze`, move the flagged files aside and retry. Verified files are reused. Check [storage paths](configuration.md#storage-and-advanced-settings) before moving anything.
- Quit before updating. Run the installer again from the new source. If a configuration edit fails validation, correct the file with help from `ambient config check` and choose **Reload from disk**.
- For a tool install, run `ambient launcher remove` if you installed a launcher, then `uv tool uninstall ambient-local`. For a virtual environment use `python -m pip uninstall ambient-local` there. Preferences, maps and downloaded models remain separate.

## Try the attention steps

Try one row at a time. For the first pass use Base. Run the voice and whistle checks before starting gaze because those tests stop other inputs. Adding an input never grants Control. A fresh launch starts with both inputs off.

| Try | Expected result |
| --- | --- |
| Finish or skip the welcome tour, then choose **Setup → Replay tour**. Resize to 700 × 530 and maximize on an ultrawide monitor. | The tour launches on first use. The main panel stays centered, text stays readable and all controls remain reachable by scrolling. Visiting a page leaves inputs off. |
| Open **Calibration → Keyboard** and press Ctrl+Alt+G while Ambient is active. | Move pointer lights up. The pointer stays put. Change the modifiers if the key is taken. |
| In **Commands → Voice**, add “hello there” with **Reply only** and “Good afternoon.” In a second profile, edit “move pointer here” to say “aim there”. | Test each in **Calibration → Voice**. Wait for **Speak now**. Check the transcript and action. Try **Listen** on the reply. The original wording stays available but switched off in the second profile. Switch it back on to use both. |
| Open two apps in i3. Choose **Commands → Voice → Find apps** and select one. Disable “focus here” just for that app. | Compare the same phrase for each app in **Calibration → Voice**. Later, with the camera running in Preview, look well inside each window before saying it. Only the selected app should ignore it. Use the undo arrow to restore the inherited rule. |
| Filter **Commands → Voice** for Media. Change one phrase and use the filter to check its state. Try **Nicknames** with two displays and named workspaces. | The list keeps its place. A saved nickname overrides detection. Compare automatic names before and after renaming a workspace. |
| Record Ctrl+Shift+S as a hotkey, choose an installed app or save a harmless Python snippet such as `print('test')`. | Check the phrase and action in **Calibration → Voice**. No effect runs. If testing in Control, cancel at the prompt and verify a whistle or gesture cannot approve it. |
| Choose **Calibration → Whistles → Start calibration**. Follow Range, Pauses and Patterns. Try stopping and continuing between steps. | Hold a low and high note, whistle two groups of three and try a wrong shape before the right one. A miss stays on that shape. Review stops the mic. Only Save changes the settings. |
| Start the camera and run a [gaze calibration](live-validation.md). Try P, Backspace and Space. On the left display, try a very slight tilt toward the left shoulder. | Amber shows what to adjust. If it stays amber, choose **Use this pose** or press Enter. A blink still interrupts a hold. Mint fills during measurement. A red cross signals tracking loss. Check both the five single targets and four pairs. |
| Save and try **Calibration → Gaze → Practice pointing**. Watch for the marked square moving to a neighbor. Then look near display seams and outer corners. Blink and change screens quickly. | Direct and lens scores count both hits in a pair. Thin amber means wait and bold mint means settled. No point should be available during a blink or across a gap. |
| Check Workspace in Preview, then choose **Calibration → Actions → Start practice**. Choose Point, look and press Enter. Look back and press Enter again. Repeat with Esc, a long wait or a different target. | Workspace shows tracking without rehearsal buttons. The first request confirms in Preview. The others cancel or expire. The desktop stays unchanged. Use Lens then G on Window displays. Leaving the tab ends practice. |
| In Actions practice, try **One command** with “point here”. Then use the mic button in the bottom bar for continuous voice and arm with Ctrl+Alt+Space. | After **Speak now**, gaze at speech onset selects the target. The first mic session ends before confirmation. The second stays open until you stop it or leave practice. |
| In **Commands → Whistles**, assign Rise to Move pointer and Fall to Confirm. [Enable live whistles](whistles.md) and choose **Whistles only** in the bottom bar. Enter confirmation practice again. | On a Pointer display, whistle up, pause, wait for the prompt, then whistle down. The second gesture confirms. A lone Fall does nothing. Change targets before repeating Fall to test cancellation. |
| Open **Calibration → Hands** before starting the preview. Record a one-finger pose and then a two-hand pose for Move pointer. Assign Closed fist to Confirm in **Commands → Hands**. | Compare the example and live finger labels. Neither single half should match the pair. In practice, lower both hands, hold the pair, lower them after the prompt and hold a fist. Open either palm to cancel. |
| Hide with Ctrl+H. Drag the dotted grip across displays. Expand, restore and hide again. Restart with `ambient desktop --compact`. | The panel stays in bounds, remembers its location for this profile and leaves the editor focused. Try the bottom edge, a portrait monitor and Icons only. |
| If ready, enable **Control** for one pointer move in the disposable window. | Base keyboard shortcuts may act immediately. The Careful profile requires confirmation for routine actions. Direct whistled actions ask by default. A whistle or hand cannot confirm typing or closing. |

**Back out in stages.** Ctrl+Alt+Esc cancels a request. Ctrl+Alt+M releases the mic. Ctrl+Alt+R revokes Control and leaves continuous inputs started outside practice running. Ctrl+Alt+P stops both inputs. Check **Commands → Keyboard** for conflicts or use the dock. Use Ctrl+Q while Ambient has focus to quit. Relaunch and verify that Control stays off.

## What to report

Stop testing and flag any unexpected desktop action, wrong target, capture after Stop, or loss of the exit controls. For each issue include the version, display layout, profile, input combination, precise steps, expected and observed outcome, and whether it repeats. Separate a missed command from an incorrect one. Mention any point where you had to look away or could not tell whether the mic was on.

For gaze issues, include the calibration pass, any skipped head movements, close pair scores, smoothing, hold time, estimated frame rate and whether the problem occurred at an outer edge, seam or gap. Compare the same targets in two rounds of **Practice pointing**. Report wrong, missed and repeated activations separately for each input.

Real camera accuracy, room noise, echo and gesture reliability need testing at your desk. No recordings are required. Review diagnostics for personal paths before sharing. Omit transcripts, camera frames, screenshots of private work and calibration files.
