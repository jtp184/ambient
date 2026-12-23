# Ambient 0.3.0a1 · Alpha test guide

This build is for hands-on testing on Linux with X11 and i3. Start with a disposable editor and keep **Stop all** within reach. Leave typing and closing locked. Check the [screenshots](screenshots/README.md) if a control is hard to find.

## Install, update and remove

From a checkout or unpacked source archive, run `bash install.sh` with uv available. It installs a per-user Python 3.12 tool, menu entry and verified 3.8 MB face model. Use `--no-models` or `--no-launcher` to skip either step. For a wheel, install it in a Python 3.12 environment with `python -m pip install ./ambient_local-0.3.0a1-py3-none-any.whl` and open `ambient`. The wheel leaves downloads and menu setup to you.

- Use the printed executable path if `ambient` is outside your PATH. Check `ambient --version` and `ambient doctor`. The readable report leaves sensors off. Scripts can use `ambient doctor --json`. A readable camera node still needs a live mirror check.
- For Qt launch errors, check the named XCB library, OpenGL and your X11 session. Window commands need i3 and i3-msg. Audio input needs PortAudio. Wayland desktop control is unsupported.
- A failed model or menu step can leave the app installed. Retry with `ambient models get gaze` or `ambient launcher install`. For changed files, use `ambient models check gaze`, move the flagged files aside and retry. Verified files are reused. Check [storage paths](configuration.md#storage-and-advanced-settings) before moving anything.
- Quit before updating. Run the installer again from the new source. If a configuration edit fails validation, correct the file with help from `ambient config check` and choose **Reload from disk**.
- For a tool install, run `ambient launcher remove` if you installed a launcher, then `uv tool uninstall ambient-local`. For a virtual environment use `python -m pip uninstall ambient-local` there. Preferences, maps and downloaded models remain separate.

## Try the attention steps

Try one row at a time. Adding an input never grants Control. A fresh launch starts with both inputs off.

| Try | Expected result |
| --- | --- |
| Open **Setup**. With no camera, type in Notes or try **Commands → Whistles** practice. | Merely visiting a page opens no inputs. Practice uses only the mic. Esc ends it. Dictated commands in Notes stay text. |
| Choose Watching, start the camera and [calibrate](live-validation.md). | Save five checks per display. Pointer allows direct pointing. Window needs the lens for pointing. Preview displays withhold actions. |
| Select **Practice confirming**. Choose Point, look and press Enter. Look back and press Enter again. Repeat with Esc, a long wait or a different target. | The first request confirms in Preview. The others cancel or expire. The desktop stays unchanged. Use Lens then G on Window displays. |
| Try **One command** with “point here”. Then try **Start voice** and arm with Ctrl+Alt+Space. | Wait for **Speak now**. The first mic session ends before confirmation. The second stays open between commands. Gaze at speech onset selects the target. |
| Enable [live whistles](whistles.md). Try a mapped melody in Whistles only, then a rising glide with voice on. | A direct melody takes its target after the final pause. The default rise arms one spoken command with voice on. Whistles cannot confirm. |
| Add hands in **Settings → Tracking** and enable thumbs-up confirmation. Re-enter confirmation practice. | The camera stays open. After a proposal, lower your hand then hold one thumb up for 600 ms. An open palm cancels. |
| Hide with Ctrl+H and try **Quiet background** under Appearance. | The dock leaves the editor focused. The idle ring disappears in other apps. Input state, requests, errors and Stop remain visible. Hiding or restoring cancels old targets. |
| If ready, use **Control** in the panel. Try one pointer move in the disposable window. | Base shortcuts may act immediately. Choose the supplied Careful profile before starting the camera if you want confirmation for every action. Looking alone never clicks. |

**Back out in stages.** Ctrl+Alt+Esc cancels a request. Ctrl+Alt+M releases the mic. Ctrl+Alt+R revokes Control and leaves continuous inputs running. Ctrl+Alt+P stops both inputs. Check **Commands → Keyboard** for conflicts or use the dock. Relaunch and verify that Control stays off.

## What to report

Stop testing and flag any unexpected desktop action, wrong target, capture after Stop, or loss of the exit controls. For each issue include the version, display layout, profile, input combination, precise steps, expected and observed outcome, and whether it repeats. Separate a missed command from an incorrect one. Mention any point where you had to look away or could not tell whether the mic was on.

Real camera accuracy, room noise, echo and gesture reliability need testing at your desk. No recordings are required. Review diagnostics for personal paths before sharing. Omit transcripts, camera frames, screenshots of private work and calibration files.
