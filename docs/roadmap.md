# Product priorities

The working path is camera alignment → personal calibration → checked gaze → Preview → explicit Control. See [the design](design.md) for implementation boundaries and [measurement notes](research/benchmarks.md) for prior model comparisons.

## Where to resume · 2026-12-22 Pacific / 2026-12-23 UTC

**Start with the person at the desk.** This session added [whistle practice and custom tunes](whistles.md), [pointing practice](live-validation.md#practice-without-moving-the-pointer), more visible gaze readiness and a way to choose an action before aiming. The [interaction design inspection](research/interaction-design.md) records the semiotics and human-centred design rationale. The [whistle research note](research/whistles.md) includes the experiments, limits and replay links.

1. **Whistles first.** The intended user is a skilled whistler. In Commands → Whistles, start mic-only practice, find a comfortable range and try an invented tune before showing presets. Compare standard and quick timing. Try Six notes with Melodies only, especially if the user whistles music. Live whistles remain off by default. Confirm Ctrl+Alt+M stops the mic and Ctrl+Alt+P stops both sensors. Test the handoff to voice only after **Speak now**.
2. **Check pointing after a break.** Run [camera alignment and Preview](live-validation.md). Compare direct and lens-assisted practice on the same displays. Return to the seat and run **Check again** before recentering. Keep misses, wrong targets and withheld requests separate. A useful next UI improvement is a per-display comparison of saved and fresh median, p90 and hit counts before replacing the map. Leave fitting defaults unchanged until there is desk evidence.
3. **Remaining checks.** Measure frame age, dropouts and CPU with hands on and off. Check real room noise, example playback, comfort and recall. A missed tone and a wrong binding have different consequences. Use dummy windows. No recording is needed.

**Verified at handoff.** 233 tests passed in the checkout and against the packaged wheel. Isolated X11 and i3 runs used simulated gaze and microphone events. Public recordings and generated inputs exercised the recognizers. No physical camera was available and no live mic or speaker was tested. The optional datasets and test logs live under the ignored `.lab/` directory. Commits are local on `main`.

## Priorities

1. **Verify pointing on real desks.** Compare direct and lens-assisted placement at practical target sizes on the three-display desk and a laptop. Include misses and withheld targets. Repeat after returning to the seat. Investigate separate per-display fits or drift compensation only where repeated checks show a pattern.
2. **Check the complete interaction.** Validate gaze at voice onset, first words, time to feedback, background conversation, gesture interruptions and window changes. Keep arming explicit until held-out room results support a change. Track wrong actions separately from safe abstentions.
3. **Tune steady-state cost.** Measure delivered camera rate, end-to-end lag, CPU and memory across a normal work session. Compare optional voice and hands separately. Preserve responsiveness and immediate stop on lower-power hardware.
4. **Expand from demonstrated needs.** Consider additional window systems, language models and agent adapters after the primary desktop path has evidence for them. Earlier wake-word, agent approval, QR and scene experiments remain in [the lab](../bench/README.md).

The app does not need recordings for normal use. For optional, consented measurement work see the [lab protocol](../bench/recordings.md) and [original feasibility roadmap](research/original-roadmap.md).
