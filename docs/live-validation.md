# Getting accurate gaze

The first calibration takes about 16 seconds per display if your eyes stay visible. Work from your normal seat. If you wear glasses, check for bright reflections over the pupils. Keep the camera fixed, ideally near eye level with even light from the front.

## Align once

1. Start the camera and open **Calibration**. In the mirror, look for two green eye markers and **Both eyes in view**. Turn toward the furthest corners of your workspace. Check that your eyes remain in view.
2. Use **Center** for a typical widescreen webcam. Choose **Close** if the face is distant or **Wide** for more room to turn. These change the crop before detection. They cannot restore detail that the camera missed. If your eyes look blurred, improve the light or try a higher capture size in Settings.
3. Begin calibration. Look at the center of each dot. The ring fills after your gaze settles. You can blink. Backspace repeats the previous target, and Esc leaves the saved calibration untouched. On multiple displays, follow the arrows.
4. Keep looking through the **Checking accuracy** step. The last five dots on each display are separate from the points used to learn your map. Review the plot. Long connecting lines show which areas were difficult. **Keep previous** leaves your stored map alone.

## Interpret your result

Errors are distances in logical display pixels. The median is the middle of five distances. The 90th percentile is a high-end estimate from that small sample. A check counts as a hit only when the estimate is on the intended display and the measured features are in range.

| Result | Required checks for that display | Available in Control |
| --- | --- | --- |
| Pointer | All five hits, median up to 10% and 90th percentile up to 18% of the shorter display dimension | Direct pointing, precision lens and window actions |
| Window | All five hits and 90th percentile up to 25% of the shorter dimension | Window actions and pointing through the lens |
| Preview | Below the Window threshold | Tracking and accuracy feedback only |

A passing result cannot guarantee accuracy at a particular pixel. A control target also needs a fresh, stable gaze and space for the estimated error around the point. If that area crosses a display or window boundary, Ambient waits. Try looking further inside the target.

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
