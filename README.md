# Ambient

Computer use through hyperattentive environment processing. Look, speak, whistle, or gesture, and the computer acts on what you're attending to. Local-first and CPU-only.

Status: offline CPU prototype. The CLI only previews actions.

- [Design](docs/design.md)
- [Roadmap](docs/roadmap.md)
- Research: [vision](docs/research/vision.md) · [audio](docs/research/audio.md) · [inference & actuation](docs/research/inference-and-actuation.md)

Feasibility work · [plan](docs/m0.md) · [benchmark results](docs/research/benchmarks.md)

## Try the replay

From the repository root, with Python 3.12 and uv installed, use an external
directory for the environment and model files. The lab on this desktop
already contains the models. The example outputs and angles are fictional.

```bash
export LAB=/dhd/code/ambient-lab
export UV_CACHE_DIR="$LAB/cache"
# Only create the environment on first setup.
test -x "$LAB/env/bin/python" || uv venv --python 3.12 "$LAB/env"
source "$LAB/env/bin/activate"
uv pip install -e '.[bench]'
ambient doctor
ambient replay < example.jsonl
ambient replay --platform mac < example.jsonl
python -m pytest -q
python bench/whistle.py .35 --rising
python bench/calibration.py
```

The Linux example previews moving from DP-2 to DP-1 even though gaze
changed after speech began. The macOS stub always produces an empty plan.
Doctor lists device nodes and environment hints without opening hardware.
An absent I3SOCK variable does not establish that i3 is unavailable.

For the model demo, install the linked [benchmark inputs](docs/research/benchmarks.md)
including Moonshine Base, Piper, Silero and the portrait and face task.
Run `python -m bench.integrated "$LAB"`. The other audio microbenchmarks
also use espeak and ffmpeg. Keep downloaded assets outside the repository.
Review their individual licenses before redistribution.

## Replay events

Use `ambient-emit 100 target agent` to generate one JSON line. Feed events
in timestamp order to one replay process. Times are milliseconds. Input
and previews can contain dictated text, so use synthetic examples in logs.

|Events|Meaning|
|---|---|
|level 0–4|Reset state. Levels 0 and 1 suppress all previews.|
|yaw, focus|Supply degrees as a string. Three stable samples enable explicit focus.|
|whistle, wake, hotkey|Arm the next onset for two seconds. Level 4 permits open listening.|
|onset, final|Snapshot gaze and supply a transcript within five seconds.|
|confirm, cancel|Resolve typing or closing within three seconds with matching fresh gaze.|
|target agent, approval ID|Preview prompts or pending decisions. Use approve or deny as the armed transcript.|
|gesture, code|At level 3 or higher try Thumb_Down or ambient://context/bench.|
|input, notice, voice, playback|Test notification suppression, verbal mode and playback gating.|

See [milestone coverage](docs/offline.md) before connecting any actuator.
