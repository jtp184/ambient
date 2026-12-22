# Project Ambient: Design

> Historical planning document. See the [desktop design](../design.md) and [current priorities](../roadmap.md).

Date: 2026-12-20. Original proposal.

## Intent

Computer use through hyperattentive environment processing: the computer pays attention to where you look, what you say, whistle, or gesture, and what's in front of the camera, so you can drive it **hands-free while your hands are busy** and with **less friction and fewer manual mode switches**.

First for one person's setup (an i3 desk with three monitors, plus a workbench), then released as open source. Linux first; abstract enough to port to macOS later.

**Hero moment:** *glance + speak.* Look at a monitor (or a region of it) and speak; the command applies to what you're looking at.

## Goals
- Monitor-level gaze reliably from a plain webcam; push toward region-level and beyond.
- Configurable ways to address Ambient: wake word, whistle, gesture, hotkey.
- Act on the system: i3 window/monitor control, pointer/keyboard emulation, app-specific actions.
- Act as an input/output channel for **any** agent through a hook/daemon interface.
- **CPU-only is a primary goal.** Must run on a laptop webcam and mic as well as the 2K desk webcam.
- Attention levels you raise and lower by hand, with startup defaults.

## Non-goals (for now)
- Continuous 3D reconstruction (a one-time scene model at setup is enough).
- Word-level gaze / replacing the mouse for precise pointing.
- Multi-user or multi-room.
- Mac support in v1 (only the abstractions).

## Anti-goals (would make it a failure even if it works)
- **False triggers.** Acting when you didn't mean it.
- **Creepy / surveillance.** Raw audio/video never leaves the machine and is never written to disk except in an opt-in debug capture mode that is clearly shown.
- **Fiddly setup.** Constant recalibration, or breaking when the lighting changes.

## Constraints
- Python core. Linux / i3 / X11 now.
- Local processing. The research defines where near-real-time local inference stops being possible (see `research/inference-and-actuation.md`); external inference is only for text-level LLM *targets*, never raw sensor data.
- Hardware: Ryzen 5 5600X, an RX 580 (in practice no ML acceleration), a 2K USB webcam with a mic, and a laptop as the second target.

## Approaches considered
1. **Multi-process + local bus (chosen).** Each modality is a separate Python process on ZeroMQ, with a controller managing modes and attention levels. Attention levels map directly onto starting, stopping, and throttling processes, so CPU use is controllable. It avoids the GIL, a crash in one model doesn't take the whole system down, and agents subscribe through the same bus. Cost: more moving parts and the need for a supervisor.
2. Single async daemon. Simplest to build, but it's hard to cap CPU per feature, and one failure takes everything down.
3. Reusing the Wyoming (Rhasspy/Home Assistant) voice stack. Free audio components, but it ties Ambient to that ecosystem's conventions and only covers audio.

Option 1 was chosen in the interview. Wyoming-compatible audio services remain an option to wrap later.

## Architecture

```
            ┌──────────── controller (modes, attention levels, config, supervisor) ───────────┐
            │                                                                                   │
 camera ──► vision.face (head pose, iris, blinks) ─┐                                            │
        └─► vision.hands (gestures)               ├─► PUB ──► bus (ZeroMQ) ──► router ──► actuators
        └─► vision.codes (QR/DataMatrix) [on]     │                              │        ├ i3 (i3ipc)
        └─► vision.objects [on demand]            │                              │        ├ pointer/keys (uinput)
 mic ────► audio.vad ─► audio.wake / audio.whistle┘                              │        ├ app adapters
                     └► audio.asr [armed]                                         │        └ feedback (chime/HUD/TTS)
                                                                                  └──► agent adapters (hooks CLI)
```

- **Capture is shared:** one process owns the camera and publishes frames through shared memory to vision workers, so multiple workers don't open the device.
- **Fusion** (in the router): combines `gaze.target` + `asr.final` / gesture / whistle into an intent, with a time window (e.g. the gaze target at speech onset ±300 ms).
- **Intent resolution:** grammar first, then a small local model if one proves fast enough in M0, then forwarding to an LLM target when in agent mode.
- **Actuators** sit behind a platform-neutral interface (`focus_output`, `pointer`, `key`, `scroll`, `app_action`, `feedback`).

## Modes and attention levels

Modes are separate and can be combined:
- **Armed / dormant.** Dormant = only the cheapest triggers (wake word, whistle, hotkey) run, and nothing acts.
- **Context:** `desk`, `bench`, `away`, user-defined. Each has its own gesture/voice vocabulary and default attention level. Switch by voice, by gesture, by scanning an `ambient://` QR code, or automatically from presence.
- **Verbal / silent.** Silent by default: feedback is chimes and the HUD. In verbal mode TTS is allowed.
- **Target:** OS, a specific app, or an agent. Determines where utterances go.

Attention levels (set by hand, with defaults per context, and you can trigger a ramp up or down):

| Level | Runs | Purpose |
|---|---|---|
| 0 Off | nothing | privacy |
| 1 Listening | VAD, wake word, whistle, presence at ~2 fps | dormant default |
| 2 Watching | + face/head pose at 10–15 fps, gaze monitor | default desk level |
| 3 Attentive | + hands, iris gaze, focus estimate, code scanning | bench / interaction |
| 4 Hyper | + open listening (ASR without arming), object recognition on demand | short bursts |

There is always a visible indicator of the current level (status bar segment plus an optional LED later).

## Privacy model
- Frames and audio live in in-memory ring buffers and are discarded.
- Logs contain only events and transcripts of commands.
- Debug capture is opt-in per session, shown in the status bar, and writes to a clearly named folder.

## Setup journey
1. Install, then `ambient doctor` checks the camera, mic, uinput permissions, and the i3 socket.
2. Scene setup: the guided "look at each monitor" step maps head pose to outputs (reads the monitor layout from i3/xrandr). Optional bench zone.
3. Train the wake word: record a few positive samples; background negatives are collected in opt-in debug mode.
4. Choose your addressing methods and defaults per context in the config file (TOML).
5. **Implicit recalibration** from then on: every click or keystroke on a known monitor is a labeled gaze sample.

## Left to the builder
- Exact model choices within each slot, decided from M0 benchmarks.
- Shared-memory frame transport details.
- HUD implementation (a small Tk/GTK overlay, or i3bar integration).

## Open research questions
1. The smallest intent model that runs under 500 ms at ≥95% accuracy on ~50 actions.
2. Gaze resolution actually achievable on this webcam and layout: monitor, then halves, then thirds?
3. Wake-word false-positive rate in this room with a webcam mic.
4. How robust whistle-as-vocabulary is against the room's noise sources.
5. Whether the focus estimate is useful enough to gate notifications.
6. The CPU budget per attention level on the 5600X vs the laptop.
