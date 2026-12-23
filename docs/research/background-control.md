# Working with the panel out of sight

Design review, 23 December 2026. The likely comparison for “Skydance” is OpenAI’s Skydive. I used public descriptions of the products. This is a design comparison, without a head-to-head performance test.

## What is worth borrowing?

| Reference | Useful interaction | Opportunity on a local Linux desk |
| --- | --- | --- |
| [Skydive help](https://help.openai.com/en/articles/20001745-using-skydive-on-mac-and-windows) | A shortcut summons the interface over the current task. Voice and typing coexist. The user can minimize it, mute input or end a task separately. | Keep the tiling workspace available. Give the user an obvious route back even with no system tray, a shortcut conflict or one failed input. |
| [Skydive overview](https://openai.com/index/meet-skydive/) | The system can point things out on the screen, do multi-step work and accept corrections. | Show exactly which action and target Ambient understood. Keep transient guidance local. Preserve explicit commitment for consequential actions. |
| [Apple Voice Control](https://support.apple.com/en-gb/guide/mac-help/mh40719/27/mac/27) | Names, numbers and a recursive grid help resolve ambiguous locations. Separate command and dictation modes help distinguish intent. | Support short, deliberate requests and a separate place to dictate prose. “Close” in a draft must stay a word. |
| [Talon](https://talonvoice.com/docs/reference/official.html) and its [release notes](https://talonvoice.com/dl/latest/changelog.html) | Eye, sound and speech inputs can be useful independently. A command editor and overlays aid discovery. | Make a personal whistle as easy to find and rehearse as a keyboard shortcut. Offer ways to try audio without a calibrated webcam. |

Skydive can interpret screen contents and plan across applications. Ambient at the start of this work uses a closed set of commands, fits a personal gaze map and only samples desktop pixels for an explicit lens request. Those boundaries make it possible to test the decisions on synthetic input, work offline and keep raw sensor signals on the desk.

## Design checks

1. Hide the control panel on a tiled desktop. Check that the tile is released, the input indicators remain visible, and clicking the compact controls leaves the foreground editor focused. Restore the panel with the keyboard, a pointer and a second launch. Try each path after a display disconnect or a lost input.
2. Whistle a shortcut in Preview. Check what the user can see **before** the closing pause and what happens after a wrong note, a partial tune, a longer tune with a shared prefix and an interruption. Compare correct detections, wrong bindings and withheld input separately.
3. Dictate a sentence containing a command. Verify the absence of desktop actions. Try a false start, a silence, an interruption, a model error and a late recognition after stopping. Check the local status response for leaked text.
4. Listen to spoken feedback. Try cancelling in mid-sentence. Inject the playback into the mic path and verify that it cannot complete a whistle or become a command. Repeat with slow or missing playback and after switching profiles.
5. Use only dummy windows for action tests. Change target position, focused client and modifier state between proposal and confirmation. Verify a refusal or cancellation on ambiguity. Stop from every overlay.

The [desk protocol](../live-validation.md) and [whistle trials](whistles.md) cover the physical checks. A rendered window, a generated tone or an offline decoder result cannot establish real-world comfort, microphone accuracy or unattended safety.
