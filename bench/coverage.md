# Offline milestone coverage

This is the historical feasibility checklist for the standalone lab. See the [current desktop roadmap](../docs/roadmap.md) for the product.
[Measurements](../docs/research/benchmarks.md) distinguish timings from functional tests.

|Stage|Working offline|Remaining engineering and evidence|
|---|---|---|
|M0|Two-voice endpoint trials, paired wake and gaze models, 120 s concurrent CPU run, labeled replay scoring|Compare EyeTrax and larger intent models. Measure laptop and room performance.|
|M1|Supervised ZeroMQ replay, level-controlled shared RGB workers, calibration, i3 tree snapshots, i3bar output|Device capture, guided setup, persistent status service and i3 event subscription.|
|M2|Pitch triggers, wake-to-command timing, bounded speech segmentation, ASR, gaze, window previews, synthetic chimes and text HUD|Capture integration, real endpoint validation, false triggers per hour and uinput.|
|M3|Agent prompt and decision previews, sentence-level Piper loopback with playback gating|Authenticated agent hooks, reconnect handling, speaker playback and acoustic echo tests.|
|M4|Stable raw hand labels, latched QR events, context and part allowlist, rising and falling whistles|Test real recognition jitter, working distance and clutter. Expand vocabulary where useful.|
|M5|Input suppression, blink counts, stable gaze duration, synthetic grid calibration and recentering|Validate attention signals, region accuracy and pointer studies. Keep adaptive updates disabled until drift and abrupt shifts are evaluated.|
|M6|Wheel test, Linux plans, macOS stub and object selection by point|Distribution and license review, real adapters, hand localization and grasp association.|

## Reproducible offline checks

From the repository root with the bench environment activated, run
`python -m bench evaluate --strict bench/examples/example-scored.jsonl bench/examples/example-confirmation.jsonl`.
The fixtures cover unarmed speech, gaze movement, duplicate transcripts and a close command that requires confirmation and ignores repeated confirmation.
For more model trials use the inputs linked in the measurement notes.

```bash
python -m bench.assets all
python -m bench.regions
python -m bench.wake .lab
python -m bench.address .lab
python -m bench.gaze .lab
python -m bench.contours
python -m bench.vision .lab
python -m bench.objects .lab
python -m bench.feedback .lab
python -m bench.integrated .lab
```

The demos exercise separate paths. The integrated replay uses the face
worker, rising whistle, endpoint detector, recognizer and router. The
multi-worker vision trial and sentence loopback run independently. No
experiment forwards real decisions to an agent or operates the desktop.

## Next evaluation

Use separate tuning and held-out sessions. Record only with explicit debug
capture consent and a visible indicator. Label intended outputs, command
boundaries, interruptions and periods of unrelated activity. Score wrong
actions separately from abstentions. In particular test lost first words,
changing gaze mid-command, repeated gestures and stale confirmations.
Measure the complete path from end of speech through preview, including
endpoint delay. Compare both machines at each level before picking defaults.
