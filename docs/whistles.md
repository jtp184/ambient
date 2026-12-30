# Whistle controls

Start in **Calibration → Whistles**. Choose live actions in **Commands → Whistles**. A microphone is enough to practice. You can explore the examples without any devices or model downloads. Live whistles start off.

**If you already whistle tunes**, try **Melodies only** and the **Six notes** collection. Start with one action. Whistle the first pitch wherever it feels comfortable. Take a short break between notes and follow the shape. Speed up only when you can repeat it reliably.

## Calibrate your whistles

Choose the recognition mode you plan to use in **Commands → Whistles**. Leave live whistles off. In **Calibration → Whistles**, choose **Start calibration**. This stops the camera, voice and Control. The mic listens for up to a minute per session and sends no desktop commands.

1. **Range.** Hold a comfortable low note for half a second, wait a second and repeat with a higher note. Aim for at least 300 Hz between pitches. Ambient leaves extra room around your notes. Bends need a wider interval.
2. **Pauses.** Whistle three short notes, rest as you would between commands and repeat the group. The notes can drift or change pitch within your range. Make each release clear. The [six bars](screenshots/test-whistle.png) grow with the peak volume of each note and fill when it ends. Keep the four gaps within the groups shorter than the middle break. Ambient uses this difference to choose the final pause.
3. **Patterns.** Follow the [highlighted shape](screenshots/whistle-check.png) using the proposed settings. A continuous line means one breath. Separate marks mean individual notes. Wait through the closing pause after each attempt. A missed shape stays highlighted. Glides checks Rise and Fall. Glides + melodies adds Up · Down. Melodies only checks Up · Down and Down · Up. Bends + melodies checks Arch, Dip and Up · Down.
4. **Review.** The mic stops after all shapes match. [Compare the pitch range and final pause](screenshots/whistle-review.png) with your current settings. **Redo pauses** keeps the range and repeats timing and pattern checks. **Save calibration** applies both settings to the selected profile. Saving keeps your existing Live whistles setting.

**Stop**, Esc, leaving the page, switching windows or the timer ends listening. Choose **Continue** to resume from the current step. An interrupted pair of three-note groups starts over. **Start over** clears the draft. **Stop all** clears the results and releases both inputs. No audio is saved.

## Try a pattern

Choose **Test a pattern** to see an example. Time runs left to right. The center of each bar shows pitch. Taller, brighter bars are louder. Watch for clear gaps between notes. An amber dash marks a brief dropout or uncertain sound. A change of pitch alone does not separate notes. If a note keeps going, let the whistle fade further before the next one. If Play is available, listen with the mic off. Choose **Test pattern** to compare your whistle with the example. Up to five recent detected attempts appear, newest first. An unheard attempt needs to be counted separately. A match can describe a shape that is off in your live mode.

For **Up · Down**, whistle low, high, low. Try a quarter second per note, gaps of 0.12–0.2 s and half a second of silence at the end. After stopping, **Use last tune** opens the latest recognized melody in the editor. **Clear** returns to the example. **Guided calibration** returns to any unfinished calibration.

## Pitch and timing

Open **Pitch & timing** for manual adjustments. Changing these settings clears an unfinished calibration.

- The default band is 1,000–4,000 Hz. The adjustable limits are 500–5,000 Hz with at least 500 Hz between them. A narrower band can exclude sounds you do not intend to use. If an example cannot fit, widen the band or use fewer consecutive steps in one direction.
- **Quick notes** is for crisp, separate chirps. Try 0.1–0.3 s per note. With standard timing, try 0.2–0.4 s. Keep gaps distinct. Allow at least two clear audio blocks of release, about 64 ms in standard timing and 32 ms in quick timing, plus room for the note to fade.
- **Final pause** defaults to 384 ms and can range from 256 to 800 ms. Shorten it to finish sooner. Lengthen it if the app splits your tune. Keep ordinary gaps shorter than the final pause. The detector rounds up to a whole 32 ms block, or 16 ms for quick notes.
- **Up** and **Down** describe changes from the previous note. Try about two to four semitones. **Same** means release and repeat that pitch. The app ignores the starting key. Loudness, exact rests and the size of a clear step are not separate commands.

## One breath, two directions

Choose **Commands → Whistles → Bends + melodies**. This replaces one-way glides and keeps your separate-note tunes. Choose **Try** beside Arch or Dip for the shape and an optional sound example. No live activation is needed to practice.

- **Arch** goes up, then returns to the starting pitch. By default it arms one voice command. Wait for **Speak now**.
- **Dip** goes down and back. By default it cancels. Either bend can trigger a desktop action, confirm a request, control the session or be ignored.
- Whistle one continuous sound for about half a second. Try moving about five semitones each way. Return near your starting pitch and leave a short pause. Avoid steps or a second turn. The detector waits for about 0.13 s of release. Leave the full melody pause between attempts.

For a quiet workflow without speech recognition, assign Arch to **Precision lens** and Dip to **Cancel**, turn on live whistles after calibrating and use the mic button in the bottom bar for **Whistles only**. Look at a small target, arch once, then look inside the lens and press G or use a Point melody. Stay in Preview while learning.

## Make a vocabulary

The [command list](screenshots/whistle-commands.png) shows what each shape does and whether it will ask first in Control. The status beside **Live whistles** tells you when the mic is listening. **Last test** shows a practice match. **Last heard** stays visible as you scroll. If a whistle asks for confirmation, the card updates when you approve, cancel or let the request expire. Choose **Assign** to use an unassigned melody. Nothing runs for an unassigned tune.

In **Commands → Whistles**, choose [**New melody**](screenshots/whistles.png). Start with an imaginary first note and add two to six steps. Every tune has three to seven notes and at least one pitch change. The chart shows one possible rendition. Check the action, then choose **Practice** or **Assign**. A duplicate cannot be assigned. A warning about a similar tune is a chance to make them more distinct. Choose **Assigned** to see, change or remove existing shortcuts.

With an empty collection you can assign an entire suggested set. **Short tunes** uses three or four notes. **Six notes** gives each action a longer shape. The mirrored pairs below distinguish direction. A missing note leaves only five, and changing one pitch can change at most two adjacent steps. Neither alone makes another six-note shortcut in this set. Extra sounds or mixing in shorter assignments can still cause a different match.

| Action | Six notes, starting on any pitch |
| --- | --- |
| Precision lens | Up · Up · Same · Down · Down |
| Move pointer | Down · Down · Same · Up · Up |
| Focus window | Up · Down · Up · Up · Down |
| Cancel | Down · Up · Down · Down · Up |
| Scroll up | Up · Same · Up · Same · Up |
| Scroll down | Down · Same · Down · Same · Down |
| Speak once | Same · Up · Up · Up · Same |
| Turn off mic | Same · Down · Down · Down · Same |

You can also bind **Hide or show panel**, focus display, pause or play media, and workspaces 1–10. The panel shortcut changes the layout and clears the previous target. It is ignored during a request or in the lens. Try giving your own familiar sound to each action before learning all eight. Assignments belong to the current [profile](configuration.md#whistle-settings).

## Confirm by whistling

In **Commands → Whistles**, set Rising glide to **Move pointer** and Falling glide to **Confirm**. Choose **Glides only** and enable **Live whistles**. Start the camera with a saved Pointer calibration. Open **Calibration → Actions → Start practice** and use the mic button in the bottom bar for **Whistles only**.

1. Look at a target. Wait for the mint ring to close. Whistle up once and stop.
2. Wait for the prompt. If spoken feedback is playing, let it finish. Keep looking at the same point and whistle down before the timer expires.
3. Check the confirmed preview. Whistle down once with no request pending. Nothing should run. Try looking away between proposal and confirmation. The original target must still match.

You can assign **Confirm** to an arch, dip or a separate melody instead. With voice commands, keep the mic open using **Voice + whistles**. A one-command mic closes before you can whistle a response. To cancel without a mapped whistle, press Ctrl+Alt+Esc.

## Follow a tune from another app

With **Show matches as I whistle** on, two released notes that start an assigned melody bring up a small guide. The lit dots show your progress. If several tunes fit, keep going. When just one fits, the outlined dot shows the next step. **Pause for** means you can finish that shortcut by waiting for the bar to fill. Continue before it fills if you meant a longer tune. The detector still needs an exact match after the full pause. Looking at the guide can change your target, so keep your eyes on the window you intend to control.

The guide works with the panel hidden. Turn it off in the Melodies section of **Commands → Whistles** for a quieter desktop. During live use the mic worker sends the guide relative steps and pause progress. It sends no pitch trace.

## Use it live

1. Start the camera, calibrate, and stay in **Preview**. Return to **Commands → Whistles → Live whistles**. Choose **Glides only**, **Glides + melodies**, **Bends + melodies** or **Melodies only**. Turn on live whistles. Quiet disables live use.
2. Click the microphone in the bottom bar. If the voice model is installed, choose **Whistles only** or **Voice + whistles**. Without the model, the mic starts in whistle mode. Turning on the preference by itself never starts a microphone. With the default glides, rise means Speak once and fall means Cancel. Either can be reassigned or ignored. Speak once needs voice.
3. Look at the target and whistle. Keep looking through the closing pause. For a direct melody shortcut, the target is taken at the end of that pause. For Speak once, wait for **Speak now**, then say a command. Gaze at speech onset supplies the target. If you start too early, a quiet-pause check may ask you to try again.
4. Preview shows proposed desktop actions. The lens can open in Preview and temporarily holds a screen crop in memory. In **Control**, direct whistle operations ask for confirmation by default. Turn off **Settings → Safety → Confirm whistled actions** for immediate actions where allowed by your profile. A spoken desktop command armed by whistle still asks. Typing, closing, sending hotkeys, launching apps and running code require explicit confirmation. To approve these by whistle, enable [whistle approval](configuration.md#approving-sensitive-actions) and map **Confirm**. This starts off.
5. Cancel dismisses an active request or lens. You can also assign **Return to Preview** and **Stop all** to a glide, bend or melody. Either can interrupt a request. Whistles cannot start a device or enable Control. **Ctrl+Alt+M** turns the microphone off, leaving gaze and the current Preview or Control choice in place. **Ctrl+Alt+R** returns to Preview with a continuous mic started outside practice still on. To end both sensors and return to Preview use **Ctrl+Alt+P** or **Stop all**. If you changed the modifiers, check **Commands → Keyboard**.

Glides can match everyday whistling, sirens and animal calls. A glide is recognized as soon as enough of it is heard, so a long slide within a tune can win in the combined mode. Melodies only avoids this conflict. Turn the mic off when whistling for fun. See the [recording and noise trials](research/whistles.md) for the limits of these checks.
