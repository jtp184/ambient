# Offline milestone coverage

The roadmap exit criteria remain open. All experiments are local and CPU-only.
[Measurements](research/benchmarks.md) distinguish timings from functional tests.

|Stage|Working offline|Remaining engineering and evidence|
|---|---|---|
|M0|CPU harness, audio and vision trials, two-voice endpoint comparison, paced joint CPU runs|Compare LiveKit wake, L2CS, EyeTrax and larger intent models. Measure sustained load, laptop and room performance.|
|M1|Device hints, TOML, supervised ZeroMQ replay process, shared-memory portrait worker, calibration proposals and yaw hysteresis|Multi-worker scheduling, camera owner, live calibration guidance, persistent level indicator and i3 integration.|
|M2|Whistle, bounded speech segmentation, ASR, gaze and optional container tracking|Capture integration, i3 window observations, endpoint validation and uinput. Validate with held-out speakers before enabling actions.|
|M3|Event emitter, agent target and single pending decision, playback gating, separate TTS benchmarks|Authenticated agent hooks, request correlation across reconnects, chimes, HUD and playback. Gesture previews must never grant real permissions.|
|M4|Latched gesture and QR events, context and part allowlist, rising whistle|Test recognition jitter, expand gestures and pitch contours, test clutter and working distance.|
|M5|Input suppression, blink counts, stable gaze duration and simulated calibration updates|Validate attention signals, region accuracy and pointer studies. Keep adaptive updates disabled until drift and abrupt shifts are evaluated.|
|M6|Isolated wheel test, Linux plan and macOS stub, object inference timing|Distribution and license review, real adapters and pointing or hand-object association.|

## Next evaluation

Use separate tuning and held-out sessions. Record only with explicit debug
capture consent and a visible indicator. Label intended outputs, command
boundaries, interruptions and periods of unrelated activity. Score wrong
actions separately from abstentions. In particular test lost first words,
changing gaze mid-command, repeated gestures and stale confirmations.
Measure the complete path from end of speech through preview, including
endpoint delay. Compare both machines at each level before picking defaults.
