# Product priorities

The working path is camera alignment → personal calibration → checked gaze → Preview → explicit Control. See [the design](design.md) for implementation boundaries and [measurement notes](research/benchmarks.md) for prior model comparisons.

## Alpha 0.4.0a4 · 2026-12-30

[First-run setup](configuration.md#first-run-setup) connects device selection, optional downloads, workspace nicknames and speech settings to the calibration tabs. The [Workspace camera view](configuration.md#workspace-views) replaces the 3D previews. It draws eye and hand landmarks on the mirror and shows microphone frequencies. The separate scene model and renderer have been retired. Face and palm selection still compare distances.

Gaze shows saved scores before camera startup. New calibration reads sustained corrections and marks progress. The [small-movement replay](live-validation.md#repeatable-filter-checks) compares jitter and response time. Use the [alpha test guide](alpha-testing.md) to check nearby targets, monitor edges and posture changes on a real desk.

## Alpha 0.4.0a3 · 2026-12-30

This release improved orbit stability, depth relief, note releases, reticle motion and nearer face and palm selection. The Hands page has an alignment mirror and shows which gestures can be captured. Sound settings add three timbres and three more built-in cues.

[Gaze setup](live-validation.md#choosing-the-path) follows one animated light across the desktop with local spoken instructions and a tap for each hold. The fit and its independent checks share one trip around each display. Check missed prompts and pointing accuracy on real desks, especially after a change of posture. Try muting with M and compare saved scores before replacing a map.

## Alpha 0.4.0a2 · 2026-12-29

Workspace, Gaze and Hands shared a live camera reconstruction. The [research notes](research/scene-depth.md) preserve the measurements from that experiment.

[Reticle motion](live-validation.md#repeatable-filter-checks) now runs between camera frames. Compare short sweeps and sudden stops across different frame rates. Check that the visual prediction always yields to a fresh, settled target.

## Alpha 0.4.0a1 · 2026-12-27

The first 0.4 build introduced an optional depth estimator and a separate 3D diagram of the displays. Feedback led to replacing the diagram with the camera scene in 0.4.0a2.

## Alpha 0.3.0a5 · 2026-12-27

The tour starts with a camera-free pointer demo, then guides users through eye alignment, calibration grades and a practice command. Hands tracks consecutive video frames and draws the joints over a live camera mirror. Follow the [alpha test guide](alpha-testing.md) to check the prompts with and without a saved map. Compare hand stillness, movement, responsiveness and release behavior at several tracking rates.

## Alpha 0.3.0a4 · 2026-12-27

The [alpha test guide](alpha-testing.md) covers the new in-app tour, floating panel, gaze feedback, whistle commands, pose presets, sound choices and approval permissions. Test a second calibration with a saved map, and watch for incomplete rings, stale targets or false confirmations. Try whistling the two groups of three at different pitches. Check whether the volume strip explains any missed pauses.

## Alpha 0.3.0a3

The detailed gaze pass now gives color and motion feedback at the target, with a manual pose fallback. The tour explains how to use it. A guided whistle check measures range and pauses before testing patterns. Voice and hands use searchable libraries. Voice supports custom hotkeys, app launches, snippets and automatic destination names. Hand capture supports side-specific and simultaneous poses.

## Alpha 0.3.0a2 · 2026-12-25

Follow the [alpha test guide](alpha-testing.md) for installation, workflow checks and safe exits. This release responds to feedback on ultrawide layout, gaze jitter and screen edges, ring readability, first-use setup and command customization. It includes a replayable tour, a common Calibration page, per-phrase switches and spoken replies, recorded static hand poses, whistle confirmation and a movable dock.

The checkout suite and isolated X11/i3 exercises use simulated devices and gaze. Local model checks use fixture images and synthesized speech. A missed phrase is a reason to check recognition under realistic conditions. Physical camera accuracy, gesture reliability, room noise, feedback quality and echo remain open. See the [background and audio checks](live-validation.md#check-background-and-audio-controls).

## Priorities

1. **Verify pointing on real desks.** Compare direct and lens-assisted placement at practical target sizes on the three-display desk and a laptop. Include misses and withheld targets. Repeat after returning to the seat. Investigate separate per-display fits or drift compensation only where repeated checks show a pattern.
2. **Check the complete interaction.** Validate gaze at voice onset, first words, time to feedback, background conversation, gesture interruptions and window changes. Keep arming explicit until held-out room results support a change. Track wrong actions separately from safe abstentions.
3. **Tune steady-state cost.** Measure delivered camera rate, end-to-end lag, CPU and memory across a normal work session. Compare optional voice and hands separately. Preserve responsiveness and immediate stop on lower-power hardware.
4. **Expand from demonstrated needs.** Consider additional window systems, language models and agent adapters after the primary desktop path has evidence for them. Earlier wake-word, agent approval and QR experiments remain in [the lab](../bench/README.md).

The app does not need recordings for normal use. For optional, consented measurement work see the [lab protocol](../bench/recordings.md) and [original feasibility roadmap](research/original-roadmap.md).
