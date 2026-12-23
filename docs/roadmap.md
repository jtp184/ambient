# Product priorities

The working path is camera alignment → personal calibration → checked gaze → Preview → explicit Control. See [the design](design.md) for implementation boundaries and [measurement notes](research/benchmarks.md) for prior model comparisons.

## Pause point · 2026-12-23

The [floating dock](configuration.md#background-controls), [whistle guide and Arch/Dip controls](whistles.md), [local Notes editor](configuration.md#notes) and [spoken replies](configuration.md#spoken-replies) are integrated. See the [screenshots](screenshots/README.md), [background interaction review](research/background-control.md), [whistle trials](research/whistles.md#single-breath-bends) and [speech trials](research/audio.md#short-replies-and-reading-aloud). The comparison uses OpenAI Skydive as the likely reference for “Skydance”. Ambient still uses explicit local commands. It has no general screen-understanding or multi-step planning engine.

**Verified at handoff.** All 261 tests passed in the checkout and against the packaged wheel. Isolated X11 and i3 checks used dummy windows, simulated gaze and microphone events. The tiled editor reclaimed the panel's space and kept keyboard focus during dock interaction. Public clips and generated input exercised the audio paths. Both speech engines rendered to a test player. Physical camera accuracy, recognition in the room, speaker quality and echo remain unverified. The optional datasets, models and test logs stay under the ignored `.lab/` directory.

### First session back

1. **Run the [background and audio checks](live-validation.md#check-background-and-audio-controls).** Start in Preview. Try bends and melodies at the desk, including ordinary music and conversation. Compare misses with wrong bindings. The drop in bend detection in louder mixtures makes real microphone placement important.
2. **Try dictation and spoken replies.** Compare phrase pauses in Notes, check sentence joins and try interrupting playback. Check cold-start time against the confirmation deadline. Keep the camera off for the initial audio checks.
3. **Return to [pointing practice](live-validation.md#practice-without-moving-the-pointer).** Compare direct and lens-assisted placement after a break. A useful next UI change would show saved and fresh median, p90 and display hits side by side before replacing a map.
4. **Evaluate the next interaction.** Try a keyboard-searchable command overlay that preserves the original target when the main tile is hidden. Check focus changes, cancellation and command discovery before expanding the action set.

## Priorities

1. **Verify pointing on real desks.** Compare direct and lens-assisted placement at practical target sizes on the three-display desk and a laptop. Include misses and withheld targets. Repeat after returning to the seat. Investigate separate per-display fits or drift compensation only where repeated checks show a pattern.
2. **Check the complete interaction.** Validate gaze at voice onset, first words, time to feedback, background conversation, gesture interruptions and window changes. Keep arming explicit until held-out room results support a change. Track wrong actions separately from safe abstentions.
3. **Tune steady-state cost.** Measure delivered camera rate, end-to-end lag, CPU and memory across a normal work session. Compare optional voice and hands separately. Preserve responsiveness and immediate stop on lower-power hardware.
4. **Expand from demonstrated needs.** Consider additional window systems, language models and agent adapters after the primary desktop path has evidence for them. Earlier wake-word, agent approval, QR and scene experiments remain in [the lab](../bench/README.md).

The app does not need recordings for normal use. For optional, consented measurement work see the [lab protocol](../bench/recordings.md) and [original feasibility roadmap](research/original-roadmap.md).
