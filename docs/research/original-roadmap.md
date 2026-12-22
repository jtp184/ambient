# Project Ambient: Roadmap

> Historical planning document. See the [desktop design](../design.md) and [current priorities](../roadmap.md).

[Original offline coverage](../../bench/coverage.md) · [measurements](benchmarks.md)

Each milestone ends with something you can use or measure. The order puts the hero moment (glance + speak) as early as possible, behind a benchmark gate.

## M0: Feasibility bench (research made concrete)
Goal: replace the directional numbers in `docs/research/` with measurements from this machine and the laptop.
- [ ] Connect the 2K webcam; record a short consented test set (look at each monitor, speak commands, whistle, gestures) with debug capture.
- [ ] Benchmark harness: per-model CPU %, latency p50/p95, fps, RAM. Runs on the desktop and the laptop.
- [ ] Vision: MediaPipe face landmarker (head pose → 3 monitors accuracy), L2CS MobileOne vs ResNet50, EyeTrax calibration error.
- [ ] Audio: Silero VAD; openWakeWord vs livekit-wakeword false positives per hour in the room; Moonshine vs Parakeet vs Nemotron streaming latency on short commands; DSP whistle detector.
- [ ] Intent: grammar baseline vs small LLMs (sub-1B, Gemma 4 E4B, Qwen 3.5 4B) on a 50-action test set with a constrained output grammar.
- [ ] Output: Piper vs Kokoro time to first audio.
- **Exit:** a results table in `docs/research/benchmarks.md`, model picks per slot, and the CPU budget per attention level.

## M1: Skeleton + glance-to-focus
- [ ] Repo scaffolding: Python package, ZeroMQ bus, event schema, controller/supervisor, TOML config, `ambient doctor`.
- [ ] Shared camera capture process.
- [ ] `vision.face` → `gaze.monitor` events with hysteresis.
- [ ] i3 actuator: focus the gazed output (behind a hotkey first, to avoid Midas-touch focusing).
- [ ] Status bar indicator of the attention level.
- **Exit:** look at a monitor, press a key, and that monitor is focused. CPU at level 2 is within budget.

## M2: Glance + speak MVP (hero moment)
- [ ] Audio pipeline: VAD → wake word / whistle / hotkey arming → streaming ASR.
- [ ] Fusion in the router: gaze at speech onset + utterance → intent.
- [ ] Command grammar v1: focus, move window to, workspace, scroll, play/pause, close, "type …".
- [ ] uinput pointer/keyboard actuator.
- [ ] Silent feedback: chimes + HUD toast.
- **Exit:** "*whistle* … move this to the left" works on the gazed window. False triggers are logged and counted.

## M3: Agent target
- [ ] `ambient-emit` CLI plus an agent adapter interface.
- [ ] Claude Code adapter: dictation → prompt; approval requests → chime/HUD; voice/gesture approve and deny.
- [ ] Verbal mode: Piper TTS, sentence-streamed, half duplex.
- **Exit:** drive a Claude Code session hands-free at the bench.

## M4: Bench mode
- [ ] Context modes plus `ambient://` QR scene codes.
- [ ] zxing-cpp scanning at level 3; payload router (part numbers, URLs, custom actions).
- [ ] Hand gesture vocabulary for bench (robust coarse poses).
- [ ] Whistle-as-vocabulary (pitch contours).
- **Exit:** walk to the bench, scan the scene code, and control the system with gestures and whistles.

## M5: Attention and refinement
- [ ] Focus estimate (blink rate, gaze stability, input cadence) → `attention.focus` events.
- [ ] Notification/agent-chatter gating based on focus.
- [ ] Region-level gaze with implicit recalibration; MAGIC-style gaze-warp pointer.
- [ ] Optional local intent LLM for paraphrases (if M0 says it's fast enough).

## M6: Open-source readiness
- [ ] Setup journey polish, docs, config examples.
- [ ] Actuator interface proven by a stub macOS backend (pyobjc CGEvent + AeroSpace).
- [ ] Object recognition on demand ("what am I holding").

## Immediate next steps
1. Approve or correct `docs/design.md`.
2. Plug in the 2K webcam (no `/dev/video*` was present on 2026-12-20).
3. Extend the [M0 harness](m0.md) with joint load and held-out evaluation.
