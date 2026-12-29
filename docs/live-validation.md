# Getting accurate gaze

Allow about 75 seconds per display for calibration, plus time for pauses, blinks and head movements. Work from your normal seat. If you wear glasses, check for bright reflections over the pupils. Keep the camera fixed, ideally near eye level with even light from the front.

## Align once

1. Choose **Start camera** at the top of the panel and open **Calibration → Gaze**. In the mirror, look for two green eye markers and **Both eyes in view**. Turn toward the furthest corners of your workspace. Check that your eyes remain in view.
2. Use **Center** for a typical widescreen webcam. Choose **Close** if the face is distant or **Wide** for more room to turn. These change the crop before detection. They cannot restore detail that the camera missed. If your eyes look blurred, improve the light or try a higher capture size in Settings.
3. Choose **Begin calibration**. Follow the filled dot and the arrows between displays. Amber brackets mean the target is settling or you need to adjust. A mint ring fills while Ambient measures a hold. It should close completely before the dot moves, even on a repeat calibration. A red cross means it lost the eye signal. Blink as needed. **P** pauses or resumes, **Backspace** repeats the previous target and **Esc** exits without replacing your saved calibration.
4. Look at 17 positions on each display. Each hold takes at least 900 ms after settling. At the center, [follow the instructions](screenshots/head-turn.png) to turn, raise and lower your chin, tilt toward each shoulder and return to your usual position. Keep your eyes on the center. If the dot stays amber while you’re already in position, press **Enter** or click **Use this pose**. It accepts the head angle for this target and measures a fresh hold. **Space** skips the remaining head movements on this display.
5. When [two dots appear](screenshots/close-pair.png), look at the filled one. When they swap, move just your eyes. The app repeats the pair if your head turns between holds. Each display has four training pairs, one in each direction.
6. Finish **Checking accuracy** and **Checking close pairs**. These use five single targets and four new pairs per display. Inspect the [plot](screenshots/calibration.png). Longer lines mean larger errors. **Save calibration** applies the results to all displays. **Keep previous** leaves your stored map alone.

With the camera off, hover over the simulated displays in Workspace to [see the saved calibration](screenshots/saved-map.png). An older map may show only hit counts. Use **Check again** and **Save checks** for individual points.

The reticle reports whether Ambient can measure your pose and a steady gaze. The independent checks tell you how closely the finished map predicts the targets. Adjust everyday dwell time separately under **Settings → Tracking → Hold time**.

Use **Check again** to repeat just the checks with your existing fit. New maps include the fresh pair tests. Older maps saved without pairs still use the five single targets. The [comparison](screenshots/recheck.png) puts saved numbers below fresh ones and flags a drop in grade. **Save checks** updates the measurements without changing the fit. **Keep previous** discards the new results.

## Interpret your result

Hover over a score heading for a short explanation. Errors are distances in logical display pixels. The median is the middle of five distances. The 90th percentile is a high-end estimate from that small sample. A check counts as a hit only when the estimate is on the intended display and the measured features are in range.

| Result | Required checks for that display | Available in Control |
| --- | --- | --- |
| Pointer | All five hits, median up to 10% and 90th percentile up to 18% of the shorter display dimension | Direct pointing, precision lens and window actions |
| Window | All five hits and 90th percentile up to 25% of the shorter dimension | Window actions and pointing through the lens |
| Preview | Below the Window threshold | Tracking and accuracy feedback only |

The grade uses only the five single targets. The separate **close pair** results measure two different things on dots spaced 52 logical pixels apart.

- **Shifts** counts how often the estimated movement followed the intended direction and distance with less than 26 px of error. A consistent offset can still give a good shift.
- **Both dots** counts pairs where each gaze estimate landed less than 26 px from its target. A good shift with few accurate landings suggests checking for an offset. Try **Recenter** if the errors point the same way across the screen.

Both scores check the full hold and each half separately, on the intended display and within the calibrated range. Four pairs give a quick check of nearby movement. Try the pointing exercise below for actual square hits. Use the lens for small controls if results vary.

A passing result cannot guarantee accuracy at a particular pixel. Amber brackets mean aim. The mint ring fills while you hold still and closes when the gaze has settled. A brief red cross marks tracking loss. Steady gaze near an outer edge can qualify for a pointer move. At a seam, Ambient waits if the estimated error reaches a second display. A gap between displays has no target. A window action also needs one unambiguous window. Look farther inside it if needed.

For a repeatable edge check, hold your gaze at the center, then near each outer corner. Cross a seam slowly and then look quickly at the middle of the next display. A single jump should briefly return the ring to amber. A deliberate move should settle on the new display. Blink once and make sure the old point cannot be used. Repeat with hands off and on to check for changes in frame rate.

### Repeatable filter checks

The [reticle tests](../tests/test_reticle.py) replay independent camera and display clocks. A synthetic 20 Hz camera supplies coordinates with 12 px of noise per axis. The display runs at 60 Hz. The two columns below use the same observations and the same command tracker. The first repeats the latest tracker coordinates until the next camera frame arrives. The second samples the animated ring. Run `python -m pytest -q tests/test_reticle.py` to check the motion limits.

| Synthetic check in 0.4.0a2 | Tracker coordinates | Visible ring |
| --- | ---: | ---: |
| Stationary hold, 95th percentile of movement per display tick | 2.24 px | 1.41 px |
| Circular sweep, largest movement per display tick | 139.82 px | 28.79 px |
| Circular sweep, 95th percentile distance from the moving test point | 113.62 px | 45.64 px |

The hold uses seed 452. The sweep uses seed 1 on a circle of radius 430 px, one turn in three seconds. Both omit the initial half-second. These checks describe visual motion with synthetic inputs. They cannot establish real webcam accuracy. The ring’s short prediction never contributes to a command or dwell timer. Try **Settings → Tracking → Smoothing** at 0 ms and 140 ms to compare the response on your camera.

#### Earlier tracker comparison

The [tracker tests](../tests/test_mapping.py) feed positions directly into the filter. They bypass the camera and gaze model. In a comparison with 0.3.0a1, each build used its default settings, a 3440 × 1440 screen, and a portrait display on the left. Both received the same 100 samples at 20 Hz per scenario.

| Synthetic input | 0.3.0a1 | 0.3.0a2 |
| --- | ---: | ---: |
| Fixed target with noise, 95th percentile of movement between frames | 16.92 px | 3.81 px |
| Same fixation, frames ready for a command | 96 | 95 |
| Alternating two frames on each side of a seam, 6 px inside, ring display changes | 49 | 0 |
| Same seam, frames ready for a command | 0 | 0 |
| 4 px inside an outer edge with 1 px noise, frames ready for a command | 0 | 96 |

The fixation uses NumPy’s default random generator with seed 43 and independent 12 px standard deviation on each axis around (1000, 1000). The edge case uses the next 100 pairs around (3436, 500). Both screens use 24 × 18 px uncertainty radii and 18 px estimated noise. The tests also cover blinks, gaps, stacked screens and intentional changes. These measurements quantify filter behavior. Real targeting accuracy still needs the practice rounds below.

## Practice without moving the pointer

With the camera on and a map saved, open **Calibration → Gaze → Practice pointing**. Choose a display and select **Start practice**. This returns to Preview, switches the microphone off and draws a practice grid. The lens enlarges the grid without taking a screenshot. Your calibration stays unchanged.

1. Look at the dot in the filled square. Sometimes the grid stays put and the highlight moves one cell to the right or up. Follow the new square with your eyes. Wait for the mint ring to close. Use the single keys shown on the board. You can also use your usual Point and Lens shortcuts.
2. For **Direct**, press **G**. For **Lens**, press **Z**, find the same dot in the enlarged view, wait for the ring to close and press **G**. You can press **Z** again to zoom further and once more to step back.
3. Each attempt briefly shows the result on the original grid. **Space** skips a target. **Esc** leaves an unfinished round with the camera on. **Stop all** also stops capture. Neither saves partial results or turns Control on.

Pointer displays have six targets, each tried once directly and once with the lens. Window displays have six lens trials. Preview-only displays need a better check before practice. The [results table](screenshots/practice.png) shows hits for 24 and 44 px squares in logical pixels. **Pairs** counts how often you hit both squares in sequence. Their centers are 32 px apart vertically or 52 px apart horizontally. An attempt counts even if the point is withheld.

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

## Practice confirming

In **Calibration → Actions**, select **Start practice**. This returns you to Preview. Choose Point, look at a target and press Enter once the ring settles. On a Window display choose Lens, press Enter and use G on the enlarged target. Look back at the marked point and press Enter again. Try Esc, a different target or a timeout. The same checks apply to requests made with a shortcut, voice, whistle or hand pose.

**End practice** or leaving the tab cancels the request and closes a mic started during practice. A continuous mic that was already running stays on. Control stays off until you choose it.

## Point precisely

In **Preview**, look near a small target. Wait for the mint ring to close. Press **Ctrl+Alt+Z**. Ambient freezes the surrounding area and enlarges it 4×, or 2× for wider uncertainty. Let your gaze settle again on the enlarged detail. Press **Z** once more for 16× or 8× total magnification. **G** proposes the pointer position. In Control it moves there without clicking. **F** focuses the underlying window. **Esc** drops the crop.

The lens shows a frozen image. Leave it and start again if the content changes. If you are trying to reach the very edge of the screen, start a little further inside it and refine your aim in the lens. [Desktop controls](../README.md#everyday-controls) also work when the main window is in the background.

## When something feels off

| Symptom | What to try |
| --- | --- |
| The marker consistently lands to one side | Choose **Recenter**. Look at each display center and repeat the checks for your map. Save if the offsets improve. |
| The left shoulder movement stays amber | Tilt your left ear gently toward your shoulder. Keep your face toward the display. Check the cue below the dot. If you’re already there, use Enter and hold still. |
| The reticle turns red | Bring both eyes back into view. For frequent losses near a side screen, check the mirror while turning and try Wide framing. |
| Accuracy varies across a display | Calibrate from your usual seat. Keep looking at the center during head movements. Compare both the plot and the close pairs before saving. |
| Accuracy falls after returning to your seat | Use **Check again**. This measures the existing map without refitting it. Recenter for a small shift. Recalibrate after moving the camera. |
| The marker shakes or trails | Increase smoothing for jitter, decrease it for lag. If the reported frame rate is low, improve lighting, lower capture size or turn off hand tracking. |
| No camera or a busy camera | Run `ambient doctor`. Check camera permissions, close other camera apps and choose the video input in Devices. A disconnected pinned camera stays selected until changed. |
| Keyboard controls do nothing | Start the camera, review **Commands → Keyboard** and change the modifiers if needed. Look inside a checked display and wait for the ring. Desktop control requires X11. |
| Focus or scroll fails | Use i3 with `i3-msg` and aim well inside one visible application window. Ambiguous floating windows, screen edges and Ambient’s own windows are excluded. |
| Words are missed | Turn the mic on, check the meter, arm and wait for **Speak now**. Use the phrases shown in Commands. Try a longer time to start speaking or to confirm. |
| Typing fails | Enable it explicitly. The editor must own keyboard focus at proposal and confirmation. Use up to 160 printable ASCII characters available on your keyboard. Some applications reject synthetic keys. |

Try this in Preview after changing lighting, camera position or screens. Visit the center and each corner area of every display, then use the lens on a small target. If the observed positions are wrong, stay in Preview and revisit alignment. Use **Stop all** at any time. No recording or exported test session is required.

## Check background and audio controls

1. Start with `ambient desktop --compact`. Check that the dock shows no active input. Restore the panel and try a second launch. With Preview tracking on, hide and restore the panel around a disposable editor. Confirm that the floating panel leaves the editor’s layout intact and the dock controls leave editor focus alone. Enable **Quiet background**, look between displays and check that the idle ring disappears, input indicators stay put and the next request is still visible.
2. Select **Bends + melodies** in **Commands → Whistles**. In **Calibration → Whistles**, rehearse an Arch and a Dip, then a short melody and one with a shared opening. Try the live guide in Preview. Pause on the last note and leave silence afterward. Check where the guide appears and whether it distracts from the target. Record counts for correct, missed and unwanted calls separately.
3. With the camera off, test “close” in **Calibration → Voice**. Expect a transcript and a description of the command if recognized. The test should never ask for confirmation or send input. Repeat with a disabled phrase and a custom reply. Try Esc and navigating away mid-phrase. Verify that the mic is off afterward and status omits the transcript.
4. Try **Settings → Sound → Speech → Listen** at low volume and compare voices. During a command session, interrupt a reply with the arm shortcut. Wait for **Speak now**. Verify that speaker output alone never completes a command or whistle. Check the confirmation deadline with the first neural reply and later replies separately.
5. Test the live whistle and hand workflows in [confirmation practice](alpha-testing.md#try-the-attention-steps). Count missed, repeated and wrong commands separately. Check that resting your hands and speaking normally leave the desktop unchanged.
6. Use **Stop all**, check both indicators, then quit. Test without sensitive data or real work in the target editor.
