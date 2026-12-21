# Research: Intent Inference, Actuation, and Agent Hooks

Status: desk research, December 2026.

## Local vs external inference: where's the line?

Rule from the interview: **everything local if physics allows.** Raw audio and video never leave the machine. Research should find out where local inference stops being "near real time."

Current picture for a 5600X, CPU only:

| Task | Local feasibility | Notes |
|---|---|---|
| VAD, wake word, whistle | Easily real-time | ~1% of one core |
| Face/hand landmarks, head pose | Real-time at 15–30 fps on 1–2 cores | Throttle to 5 fps when idle |
| Streaming ASR (short commands) | Real-time | Moonshine/Parakeet class |
| Grammar/keyword intent matching | Instant | No model needed |
| Small LLM tool-call routing (~4B, Q4) | **Seconds** | One CPU benchmark (May 2026): Gemma 4 E4B p50 ~6 s, Qwen 3.5 4B p50 ~14 s per tool-call interaction at ~9 tok/s |
| Sub-1B function-calling models (e.g. Needle, 26M) | Sub-second, probably | Narrow, needs evaluation |
| Open-vocab object detection | ~0.2–1 s per frame (estimate) | On demand only |
| Monocular depth | ~0.1–0.5 s per frame | Setup-time only |
| Agent-quality reasoning (coding, planning) | Not real-time locally | This is the line. External, or local but slow. |

**Implication:** the control loop should use **grammar first, then a small local model, then (optionally) an external model.** For most "glance + speak" commands, the target (from gaze) plus a short verb phrase can be matched without an LLM. A small local model can handle paraphrases if it stays under ~1 s, which means a sub-1B model or a 1–2B model with a tightly constrained output grammar (llama.cpp GBNF / JSON schema). Anything needing real reasoning is an *LLM target*, not part of the control loop.

Open research question: what's the smallest model that maps `{utterance, gazed monitor, focused window class, mode}` → one of ~50 actions with ≥95% accuracy in under 500 ms on this CPU? M0 benchmarks this.

## Actuation (Linux first)

| Need | Linux tool | Mac equivalent (later) |
|---|---|---|
| Focus monitor/window, workspaces, layout | **i3ipc-python** (async, events + commands) | AeroSpace / yabai CLI, or Accessibility API |
| Mouse/keyboard emulation | **python-evdev `UInput`** (kernel-level, works on X and Wayland; needs the `uinput` group/udev rule) | Quartz `CGEvent` via pyobjc |
| Window geometry, active window class | i3 tree via i3ipc; `xdotool` as a fallback | Accessibility API |
| Media control | MPRIS over D-Bus (`playerctl`) | MediaRemote / AppleScript |
| App-specific actions | Per-app adapters: browser (CDP / extension), editor (Neovim RPC / VS Code CLI), terminal | Same adapters |
| Status light / HUD | Notifications (dunst), a small always-on-top overlay window | Same |

Design consequence: an **actuator interface** with Linux implementations now. Its verbs are things like `focus_output`, `move_pointer`, `click`, `key`, `scroll`, `app_action`, and the Mac implementations come later. That covers "design abstractly enough for Mac."

Gaze-to-pointer: when gaze resolution is too coarse for direct pointing, a common technique is **gaze warps the cursor to the region, then the hand/head refines it** (the MAGIC pointing approach). Worth prototyping once region-level gaze works.

## Agent hooks ("any agent, through daemon/hook interface")

- Ambient publishes events to a local bus and accepts commands back. An agent integration is a small adapter that:
  - **inbound:** listens for `utterance.dictation` / `intent.agent.*` events and injects them into the agent (stdin, API, or a typed-keystrokes fallback);
  - **outbound:** publishes the agent's status (`needs_approval`, `done`, `error`, `message`) so Ambient can chime, show a HUD, or speak (when in verbal mode).
- Claude Code is the first adapter: its hooks (`Notification`, `Stop`, `PreToolUse`) are shell commands, so a tiny CLI (`ambient-emit <event> <json>`) is enough to connect them. Approvals by voice or gesture ("yes" / thumbs up) are then a natural feature.
- Other agents (local chat LLMs, scripts) use the same CLI or connect to the bus directly.

## Message bus

- **ZeroMQ (pyzmq)**: brokerless; PUB/SUB for sensor events plus REQ/REP or ROUTER for control. Runs on Linux and Mac. No broker process to manage.
- Alternatives considered: NATS (needs a server process), D-Bus (Linux only), Redis (a server process; overkill).
- Event schema: JSON (msgpack later if needed), topic-prefixed (`gaze.monitor`, `audio.wake`, `audio.whistle`, `asr.final`, `intent.*`, `mode.*`, `attention.level`).

## Sources
- [Docker: local LLM tool-calling evaluation](https://www.docker.com/blog/local-llm-tool-calling-a-practical-evaluation/)
- [llama.cpp CPU tool-calling engine bake-off (May 2026)](https://deemwar-products.github.io/llama-cpu-benchmarks/article-engines)
- [Best CPU-only local LLMs 2026](https://www.popularai.org/p/best-cpu-only-local-llm-2026)
- [Needle 26M function-calling model](https://dev.to/andrew-ooo/needle-review-26m-function-calling-model-for-edge-devices-3ei2)
- [Function calling with local LLMs](https://insiderllm.com/pdfs/function-calling-local-llms.pdf)
