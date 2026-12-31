# Getting accurate gaze

Work from your normal seat. If you wear glasses, check for bright reflections over the pupils. Keep the camera fixed, ideally near eye level with even light from the front.

## Align once

1. Choose **Start camera** at the top of the panel and open **Calibration → Gaze**. In the mirror, look for two green eye markers and **Both eyes in view**. Turn toward the furthest corners of your workspace. Check that your eyes remain in view.
2. Use **Center** for a typical widescreen webcam. Choose **Close** if the face is distant or **Wide** for more room to turn. These change the crop before detection. They cannot restore detail that the camera missed. If your eyes look blurred, improve the light or try a higher capture size in Settings.
3. In **Calibrate Gaze**, choose **Begin calibration** and [follow the light](screenshots/follow-light.png). When it stops, keep watching until the mint ring closes. A tap marks each capture, including the last one. Arrows and spoken directions guide you between displays. Listen for “Great!” and “Halfway there.” The **Mute** button or **M** silences both taps and speech. Unmute to hear the current instruction again. [Set up local audio](configuration.md#spoken-replies) if needed.
4. Keep looking at the center during the four [small movements](screenshots/head-turn.png) on the largest display. Turn left and right, then raise and lower your chin. The guide reads a correction if you need to change the angle or direction. If the brackets stay amber when you’re in position, press **Enter** or click **Use this pose**. Hold still while Ambient measures your gaze. **Space** skips the remaining head movements.
5. When [two dots appear](screenshots/close-pair.png), watch the filled one. Move just your eyes when it changes sides. The pair repeats if your head turns between holds. A red cross means the signal was lost. Blink as needed. **P** pauses or resumes, **Backspace** repeats the previous target and **Esc** leaves your saved calibration intact.
6. Inspect the [plot](screenshots/calibration.png) after the last hold. Longer lines indicate larger errors. **Save calibration** applies the results to all displays. **Keep previous** leaves your stored map alone.

With the camera off, open **Calibration → Gaze** to [read your scores](screenshots/saved-gaze.png) or hover over a display in Workspace to [see the saved calibration](screenshots/saved-map.png). **New Calibration** starts a fresh run after you turn on the camera. An older map may show only hit counts. Use **Check again** and **Save checks** for individual points.

The reticle reports whether Ambient can measure your pose and a steady gaze. The independent checks tell you how closely the finished map predicts the targets. Adjust everyday dwell time separately under **Settings → Tracking → Hold time**.

Use **Check again** to repeat just the checks with your existing fit. New maps include the fresh pair tests. Older maps saved without pairs still use the five single targets. The [comparison](screenshots/recheck.png) puts saved numbers below fresh ones and flags a drop in grade. **Save checks** updates the measurements without changing the fit. **Keep previous** discards the new results.

## Choosing the path

The guide visits each display once. Nine locations cover the center, corners and edge midpoints. Four more holds at the same center teach the model how the eyes compensate for head movement. The fit spans the desktop, so these four holds happen just once. The guide interleaves five additional test locations on each display. Four also start a 52 px eye movement. This totals 22 holds on one screen or 58 on three, down from 46 and 138. All test locations and their neighbors stay out of training.

We compared an expanding spiral, a figure eight and an animated path with short stops. The continuous paths cover a lot of ground in nine seconds, but a person may lead or trail the light. In the shipped loop, camera observations during travel help decide when the eyes have settled. Only stationary holds supply target coordinates. A single light also gives a less ambiguous point to follow than a scene with several moving objects.

The [replay](../bench/README.md#gaze-calibration-paths) compares 64 simulated runs at 20 Hz on a 1920 × 1080 display with a 180 ms response delay. Each row shows the mean of the per-run median and 90th percentile pixel errors on 300 unseen targets. The second column of scores uses more variation in head position. This simulation assumes the head follows part of the gaze movement.

| Calibration data | Usual posture, median / p90 | More head motion, median / p90 |
| --- | ---: | ---: |
| Previous routine, 33 fitting holds | 24.4 / 44.4 | 25.6 / 46.8 |
| Moving light, nine locations and four turns | 25.1 / 45.8 | 27.4 / 49.5 |
| Nine locations alone | 26.2 / 47.8 | 48.1 / 98.6 |
| Continuous spiral and four turns | 113.5 / 178.1 | 114.2 / 180.4 |
| Same spiral with a 160 ms timing correction | 29.1 / 52.8 | 31.5 / 57.2 |
| Spiral with estimated delay | 27.3 / 49.7 | 29.8 / 54.2 |
| Figure eight with estimated delay | 25.7 / 46.9 | 28.1 / 51.2 |

At 310 ms response delay, the fixed correction gave 94.7 px median error for the spiral, compared with 25.2 px for the moving light. Estimating the delay from the correlation between the displayed path and the head and iris measurements brought the spiral back to 27.3 px. The figure eight looks promising when the eyes follow it closely. In a separate trial at 180 ms, the simulated eyes lingered at one spot for 1.2 seconds while the target continued. Median error rose to 36.5 px for the figure eight and 31.3 px for the spiral. The guide uses short stops so the viewer can catch up.

Actual accuracy, fatigue and responsiveness still need checking with a person and a webcam.

## Interpret your result

Hover over a score heading for a short explanation. Errors are distances in logical display pixels. The median is the middle of five distances. The 90th percentile is a high-end estimate from that small sample. A check counts as a hit only when the estimate is on the intended display and the measured features are in range.

| Result | Required checks for that display | Available in Control |
| --- | --- | --- |
| Pointer | All five hits, median up to 10% and 90th percentile up to 18% of the shorter display dimension | Direct pointing, precision lens and window actions |
| Window | All five hits and 90th percentile up to 25% of the shorter dimension | Window actions and pointing through the lens |
| Preview | Below the Window threshold | Tracking and accuracy feedback only |

The grade uses only the five test locations. The **close pair** results use four of these locations and one neighbor each, spaced 52 logical pixels apart.

- **Shifts** counts how often the estimated movement followed the intended direction and distance with less than 26 px of error. A consistent offset can still give a good shift.
- **Both dots** counts pairs where each gaze estimate landed less than 26 px from its target. A good shift with few accurate landings suggests checking for an offset. Try **Recenter** if the errors point the same way across the screen.

Both scores check the full hold and each half separately, on the intended display and within the calibrated range. Four pairs give a quick check of nearby movement. Try the pointing exercise below for actual square hits. Use the lens for small controls if results vary.

A passing result cannot guarantee accuracy at a particular pixel. Amber brackets mean aim. The mint ring fills while you hold still and closes when the gaze has settled. A brief red cross marks tracking loss. Steady gaze near an outer edge can qualify for a pointer move. At a seam, Ambient waits if the estimated error reaches a second display. A gap between displays has no target. A window action also needs one unambiguous window. Look farther inside it if needed.

For a repeatable edge check, hold your gaze at the center, then near each outer corner. Cross a seam slowly and then look quickly at the middle of the next display. A single jump should briefly return the ring to amber. A deliberate move should settle on the new display. Blink once and make sure the old point cannot be used. Repeat with hands off and on to check for changes in frame rate.

### Repeatable filter checks

A single bad eye reading can make a steady gaze look like a small move. The live filter estimates typical frame-to-frame movement, trims the extremes of recent observations and responds faster to a tight group at a new location. Raw scatter, tracking gaps, display boundaries and dwell still determine whether the target is usable. The visual ring also resists flicker across a pixel boundary. Its short prediction never contributes to a command or dwell timer.

Run `python -m bench.fixation` for the [replay](../bench/fixation.py). The test feeds 1,500 samples per rate with 12 px of noise per axis, a larger disturbance every 37th sample and an optional correlation of 0.45 between successive errors. It excludes the first second. Both versions use 140 ms smoothing. Smaller step sizes mean less jitter.

| Input | 95th percentile movement per frame in 0.4.0a3 | 0.4.0a4 |
| --- | ---: | ---: |
| Independent noise, 10 Hz | 3.85 px | 2.11 px |
| Independent noise, 20 Hz | 1.94 px | 1.15 px |
| Independent noise, 30 Hz | 1.32 px | 0.66 px |
| Correlated noise, 10 Hz | 4.69 px | 3.79 px |
| Correlated noise, 20 Hz | 2.83 px | 2.77 px |
| Correlated noise, 30 Hz | 2.08 px | 1.46 px |
| Public portrait with simulated noise around the eyes, 20 Hz | 6.17 px | 3.35 px |

The optional [portrait trial](../bench/README.md#small-gaze-movements) runs the face detector on a fixed image and uses a simulated head and iris mapping. Root mean square error around the center fell from 16.51 to 14.80 px. Ready samples went from 93.9% to 93.6%. In a separate replay alternating 15 and 24 px changes, mean landing error after 250 ms went from 7.12 to 7.20 px and after 500 ms from 4.49 to 4.41 px.

The replay also draws the ring at 60 Hz. In the portrait trial its 95th percentile movement per display tick fell from 12.05 to 2.00 px. Total ring travel over the stationary target fell from 135.84 to 39.71 px per second. With independent noise at 20 Hz, the 95th percentile stayed at 1 px while travel fell from 17.27 to 11.31 px per second. These are stability and response tests. Real pointing accuracy depends on your camera and calibration.

Run `python -m pytest -q tests/test_mapping.py tests/test_reticle.py` to check small corrections, large jumps, movement between screens and the independent display clock. Compare **Calibration → Gaze → Smoothing** at 0 ms and 140 ms with your own camera.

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
| A head turn stays amber | Make a small turn while keeping your eyes on the center. Use Enter to accept your current angle and hold still. |
| Another person enters the frame | Check the alignment mirror. Ambient favors the nearer face. It cannot identify the person a saved map belongs to. Calibrate with just yourself in view. |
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
