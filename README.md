# Ambient

Computer use through hyperattentive environment processing. Look, speak, whistle, or gesture, and the computer acts on what you're attending to. Local-first and CPU-only.

Status: offline CPU prototype. The CLI only previews actions.

- [Configuration, profiles and spoken shortcuts](docs/configuration.md)
- [Design](docs/design.md)
- [Roadmap](docs/roadmap.md)
- [Live validation runbook](docs/live-validation.md)
- Research: [vision](docs/research/vision.md) · [audio](docs/research/audio.md) · [inference & actuation](docs/research/inference-and-actuation.md)

Feasibility work · [plan](docs/m0.md) · [benchmark results](docs/research/benchmarks.md)

## Try the replay

From the repository root, with Python 3.12 and uv installed, use the Git-ignored
directory for the environment and model files. The lab on this desktop
already contains the models. The example outputs and angles are fictional.

```bash
export LAB="$PWD/.lab"
export UV_CACHE_DIR="$LAB/cache"
# Only create the environment on first setup.
test -x "$LAB/env/bin/python" || uv venv --python 3.12 "$LAB/env"
source "$LAB/env/bin/activate"
uv pip install -e '.[bench]'
ambient doctor
ambient replay --config example.toml < example.jsonl
ambient replay --config example.toml --platform mac < example.jsonl
python -m pytest -q
python bench/whistle.py .35 --rising
python bench/calibration.py
```

The Linux example previews moving from DP-2 to DP-1 even though gaze
changed after speech began. The macOS stub always produces an empty plan.
Doctor lists device nodes and environment hints without opening hardware.
An absent I3SOCK variable does not establish that i3 is unavailable.

For the model demo, run `python -m bench.assets integrated` to check the
required files locally. Add `--fetch` to download missing inputs into
`.lab/`. Files with different sizes or SHA-256 hashes are reported and
left untouched. The [manifest](bench/assets.json) pins the files used
for the [offline checks](docs/offline.md), excluding older exploratory
models. These hashes record local versions and do not certify upstream
authenticity. Run `python -m bench.assets --help` for other trials.
Run `python -m bench.integrated "$LAB"`. The other audio microbenchmarks
also use espeak and ffmpeg. Keep downloaded assets in `.lab/`.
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

## Customize your setup

Start with `ambient config init`, then try `ambient config diff --profile bench`.
Run `ambient config defaults` for every built-in preference and its range.
You can experiment with `ambient replay --profile bench --set gaze.samples=2 < example.jsonl`
without editing your file. See the [configuration guide](docs/configuration.md)
for saved profiles, workspace names, confirmation rules and replay switching.

## Calibrate and inspect the replay

Run `ambient calibrate < example-calibration.jsonl` to print a candidate
configuration. Use one line per configured output and at least five yaw
samples in degrees. The median estimates the center. The spread check
rejects overlapping fixations. Review the printed TOML before saving it
to a new file and passing it with `--config`. Calibration never opens a
device or modifies the input configuration.

The CLI starts one router worker on a private Unix socket. A worker failure
ends the session. Each output line includes a status snapshot. At levels
3 and 4, `attention` reports stable monitor duration, blink events and
input events in a ten-second window (counts capped at 32 and 128). Only
input in the preceding 1.5 seconds suppresses ordinary notifications.

- Send a `gesture` with value `None` between distinct thumb gestures.
  An open palm cancels pending input. Clear a held QR with an empty `code`.
- Approval requests expire after ten seconds. A new request during that
  interval gets a busy preview. Voice decisions require arming even at
  level 4. No decision is delivered to an agent.
- To bind moves, closes, typing and scrolling to i3 container IDs, set
  `require_window = true` above the TOML tables. Send a `window` event
  with a value like `center=123` before speech and `center=` when empty.
  Changes to that target invalidate the utterance or confirmation. Clear
  the old output before reporting the same container on a new output.
  The default example permits monitor-only previews until an observation
  arrives. The replay relies on supplied observations and never queries i3.

## Additional checks

The device-free suite needs only `uv pip install -e '.[test]'` in the
activated environment. Run `bench/check-package.sh` to build both archives,
check for model files and exercise the installed wheel in an isolated
environment. Model benchmarks use the larger bench extra and local inputs
listed in the [measurement notes](docs/research/benchmarks.md).

```bash
python -m bench.endpoints .lab
python -m bench.endpoints .lab --espeak
python -m bench.load .lab --seconds 10 > .lab/load.jsonl
```

## Compare trigger policies

New starter files include a `cautious` profile. Wake-triggered and open
listening OS commands request confirmation. Spoken agent decisions need
hotkey arming and thumb decisions are disabled. Existing files retain
their preferences. See [how to add it](docs/configuration.md#confirmation-by-trigger).

## Review status and score regressions

```bash
ambient replay --config example.toml --format hud < example.jsonl
ambient replay --config example.toml --format i3bar < example.jsonl
ambient evaluate --config example.toml --strict < example-scored.jsonl
ambient chime approval > .lab/approval.wav
```

The terminal and i3bar formats show status changes without transcript,
request or window title text. The default JSON format includes payloads.
The i3bar stream ends with replay input. Chimes write synthetic WAV data
to a pipe or file. Available cues are armed, cancel, confirm and approval.

Add `"expect": null` to a replay row when no preview should appear, or
supply the exact expected preview object. Evaluation reports aggregate
counts and the first mismatch line. Unexpected confirmations are counted
separately. Unexpected previews can also be informational, so these totals
are not a false activation rate. Unlabeled lines still affect state.
Strict mode exits 1 for a mismatch or missing label. A completely unlabeled
file is an input error. Replay ignores labels.

Add `--issues` to `ambient evaluate` to see every mismatch and missing
label on stderr, such as `line 9: missed`. The report omits event and
preview payloads and leaves the JSON summary on stdout unchanged.

To simulate window observations from a saved i3 GET_TREE reply, use
`ambient-emit 100 tree --stdin < snapshot.json` and insert that line into
the replay at 100 ms. Each snapshot replaces all selections. The parser
follows each output's local focus order including floating children, clears
missing targets and rejects duplicate container IDs. Use synthetic trees
or protect these files and emitted lines, which can contain window titles.

### Score a directory of recordings

Run `ambient evaluate --config example.toml --strict --issues recordings/*.jsonl`.
Each file starts a fresh session and produces one JSON summary with a
`file` field. Strict mode finishes scoring all files before exiting 1 if
any failed. Invalid input stops the run with exit 2. Use anonymous file
names if you share reports. With no file arguments, evaluation reads stdin
and omits the file field.
