# Getting accurate gaze

The first calibration takes about 16 seconds per display if your eyes stay visible. Work from your normal seat. If you wear glasses, check for bright reflections over the pupils. Keep the camera fixed, ideally near eye level with even light from the front.

## Align once

1. Start the camera and open **Calibration**. In the mirror, look for two green eye markers and **Both eyes in view**. Turn toward the furthest corners of your workspace. Check that your eyes remain in view.
2. Use **Center** for a typical widescreen webcam. Choose **Close** if the face is distant or **Wide** for more room to turn. These change the crop before detection. They cannot restore detail that the camera missed. If your eyes look blurred, improve the light or try a higher capture size in Settings.
3. Begin calibration. Look at the center of each dot. The ring fills after your gaze settles. You can blink. Backspace repeats the previous target, and Esc leaves the saved calibration untouched. On multiple displays, follow the arrows.
4. Keep looking through the **Checking accuracy** step. The last five dots on each display are separate from the points used to learn your map. Review the plot. Long connecting lines show which areas were difficult. **Keep previous** leaves your stored map alone.

Use **Check again** to collect five fresh checks per display with the existing fit. The [comparison](screenshots/recheck.png) puts the saved numbers below the fresh ones and flags any reduction in the available controls. **Repeat check** runs just the checks. **Save checks** updates the accuracy measurements and leaves the fit intact. **Keep previous** discards the new results.

## Interpret your result

Errors are distances in logical display pixels. The median is the middle of five distances. The 90th percentile is a high-end estimate from that small sample. A check counts as a hit only when the estimate is on the intended display and the measured features are in range.

| Result | Required checks for that display | Available in Control |
| --- | --- | --- |
| Pointer | All five hits, median up to 10% and 90th percentile up to 18% of the shorter display dimension | Direct pointing, precision lens and window actions |
| Window | All five hits and 90th percentile up to 25% of the shorter dimension | Window actions and pointing through the lens |
| Preview | Below the Window threshold | Tracking and accuracy feedback only |

A passing result cannot guarantee accuracy at a particular pixel. A control target also needs a fresh, stable gaze and space for the estimated error around the point. If that area crosses a display or window boundary, Ambient waits. Try looking further inside the target.

## Practice without moving the pointer

With the camera on and a map saved, open **Calibration → Practice pointing**. Choose a display and select **Start practice**. This returns to Preview, switches the microphone off and draws a practice grid. The lens enlarges the grid without taking a screenshot. Your calibration stays unchanged.

1. Look at the dot in the filled square. The broken ring closes when your gaze settles. Use the single keys shown on the board. You can also use your usual Point and Lens shortcuts.
2. For **Direct**, press **G**. For **Lens**, press **Z**, find the same dot in the enlarged view, let the ring close and press **G**. You can press **Z** again to zoom further and once more to step back.
3. Each attempt briefly shows the result on the original grid. **Space** skips a target. **Esc** leaves an unfinished round with the camera on. **Stop all** also stops capture. Neither saves partial results or turns Control on.

Pointer displays have six targets, each tried once directly and once with the lens. Window displays have six lens trials. Preview-only displays need a better check before practice. The 24 and 44 px columns show hits at each square size in logical pixels. An attempt counts even if the point is withheld.

| Result | Meaning |
| --- | --- |
| Hit | The rounded pointer position fell inside the marked square. |
| Miss | It landed in a gap or outside all nine squares. |
| Neighbor | It landed on another square. |
| Wrong display | A direct point or the first zoom targeted another display. |
| Withheld | There was no eligible settled point when you pressed the key. |
| Skipped / Out of view | You skipped a target, or skipped because the lens excluded its center. |
| Timed out | The lens closed after ten seconds. |

Error is the median distance to the center. Time is the median from the start of a target to the point command, including zooming. Both cover points placed on that display, including misses and neighbors. They measure how you use the controls. The five calibration checks separately measure how the map estimates steady gaze.

For a return-to-seat comparison, finish a round, stop capture and leave Ambient open. After the break, restart the same camera, run **Check again** before recentering and compare the new errors with the saved ones. Repeat practice on the same display. **Show previous** switches between your last two completed rounds. Results stay in memory for this setup. **Copy results** or **Copy both** puts aggregate JSON on the system clipboard, latest first, without device names, individual gaze points, images or text from your desktop. Clipboard managers may keep a copy.

## Point precisely

In **Preview**, look near a small target. A broken ring means wait. The ring closes when your gaze settles. Press **Ctrl+Alt+Z**. Ambient freezes the surrounding area and enlarges it 4×, or 2× for wider uncertainty. Let your gaze settle again on the enlarged detail. Press **Z** once more for 16× or 8× total magnification. **G** proposes the pointer position. In Control it moves there without clicking. **F** focuses the underlying window. **Esc** drops the crop.

The lens shows a frozen image. Leave it and start again if the content changes. If you are trying to reach the very edge of the screen, start a little further inside it and refine your aim in the lens. [Desktop controls](../README.md#everyday-controls) also work when the main window is in the background.

## When something feels off

| Symptom | What to try |
| --- | --- |
| The marker consistently lands to one side | Choose **Recenter**. Look at each display center and complete five new checks per display. Save if the offsets improve. |
| Accuracy varies across a display | Run a **Detailed pass**. It adds eight targets per display and can fit a curved response. Check how the new errors compare before saving. |
| Accuracy falls after returning to your seat | Use **Check again**. This measures the existing map without refitting it. Recenter for a small shift. Recalibrate after moving the camera. |
| The marker shakes or trails | Increase smoothing for jitter, decrease it for lag. If the reported frame rate is low, improve lighting, lower capture size or turn off hand tracking. |
| No camera or a busy camera | Run `ambient doctor`. Check camera permissions, close other camera apps and choose the video input in Devices. A disconnected pinned camera stays selected until changed. |
| Keyboard controls do nothing | Start the camera, review **Commands → Keyboard** and change the modifiers if needed. Look inside a checked display and wait for the ring. Desktop control requires X11. |
| Focus or scroll fails | Use i3 with `i3-msg` and aim well inside one visible application window. Ambiguous floating windows, screen edges and Ambient’s own windows are excluded. |
| Words are missed | Turn the mic on, check the meter, arm and wait for **Speak now**. Use the phrases shown in Commands. Try a longer time to start speaking or to confirm. |
| Typing fails | Enable it explicitly. The editor must own keyboard focus at proposal and confirmation. Use up to 160 printable ASCII characters available on your keyboard. Some applications reject synthetic keys. |

Try this in Preview after changing lighting, camera position or screens. Visit the center and each corner area of every display, then use the lens on a small target. If the observed positions are wrong, stay in Preview and revisit alignment. Use **Stop all** at any time. No recording or exported test session is required.

## Check background and audio controls

1. Start with `ambient desktop --compact`. Check that the dock shows no active input. Restore the panel and try a second launch. With Preview tracking on, hide and restore the panel around a disposable editor. Confirm the editor fills the freed tile and the dock controls leave editor focus alone. Enable **Quiet background**, look between displays and check that the idle ring disappears, input indicators stay put and the next request is still visible.
2. In **Commands → Whistles**, rehearse an Arch and a Dip, then a short melody and one with a shared opening. Try the live guide in Preview. Pause on the last note and leave silence afterward. Check where the guide appears and whether it distracts from the target. Record counts for correct, missed and unwanted calls separately.
3. With the camera off, dictate “close the window and confirm” in **Notes**. Expect plain text in the draft. Test Finish, Esc and changing apps mid-phrase. Confirm that the mic is off afterward and the draft is absent from `ambient control status`. Check that Clear removes undo history.
4. Try **Settings → Speech → Listen** at low volume and compare voices. During a command session, interrupt a reply with the arm shortcut. Wait for **Speak now**. Verify that speaker output alone never completes a command or whistle. Check the confirmation deadline with the first neural reply and later replies separately.
5. Use **Stop all**, check both indicators, then quit. Test without sensitive data or real work in the target editor.
