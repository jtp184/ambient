# Offline milestone coverage

The roadmap exit criteria remain open. All experiments are local and CPU-only.
[Measurements](research/benchmarks.md) distinguish timings from functional tests.

|Stage|Working offline|Remaining engineering and evidence|
|---|---|---|
|M0|CPU harness, audio and vision trials, 50-command comparison, negative challenges|Compare LiveKit wake, L2CS, EyeTrax and larger intent models. Measure joint load, laptop and room performance.|
|M1|Device hints, TOML, in-process ZeroMQ event replay, shared-memory portrait worker, yaw hysteresis|Supervisor and cross-process event distribution, camera owner, guided calibration, persistent level indicator and i3 integration.|
|M2|Whistle, VAD, ASR and gaze replay through command previews|Continuous ring buffer, live endpoints, stable window identity and uinput. Validate with held-out speakers before enabling actions.|
|M3|Event emitter, agent target and single pending decision, playback gating, separate TTS benchmarks|Authenticated agent hooks, request correlation across reconnects, chimes, HUD and playback. Gesture previews must never grant real permissions.|
|M4|Context and part QR allowlist, gesture trials, rising whistle|Debounce repeated detections, expand gestures and pitch contours, test clutter and working distance.|
|M5|Input-based suppression and simulated calibration updates|Blink and gaze stability features, region accuracy and pointer studies. Keep adaptive updates disabled until drift and abrupt shifts are evaluated.|
|M6|Setup example, Linux plan and macOS stub, object inference timing|Package and license review, real adapters and pointing or hand-object association.|

## Next evaluation

Use separate tuning and held-out sessions. Record only with explicit debug
capture consent and a visible indicator. Label intended outputs, command
boundaries, interruptions and periods of unrelated activity. Score wrong
actions separately from abstentions. In particular test lost first words,
changing gaze mid-command, repeated gestures and stale confirmations.
Measure the complete path from end of speech through preview, including
endpoint delay. Compare both machines at each level before picking defaults.
