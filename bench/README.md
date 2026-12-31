# Ambient research lab

The [desktop](../README.md) runs independently of this directory. This source-only workspace holds candidate models, offline replay, fictional layouts and measurements. It never sends actions to the desktop. Keep downloaded assets, private labels and recordings in the ignored `.lab/` directory.

## Environment

Run from the repository root with Python 3.12 and uv.

```bash
export LAB="$PWD/.lab"
export UV_CACHE_DIR="$LAB/cache"
test -x "$LAB/env/bin/python" || uv venv --python 3.12 "$LAB/env"
source "$LAB/env/bin/activate"
uv pip install -e '.[test]'
python -m bench replay < bench/examples/example.jsonl
python -m bench evaluate --strict bench/examples/example-{scored,confirmation}.jsonl
python -m pytest -q
```

Replay and scoring need no hardware or downloaded models. The Linux example proposes moving a window from center to left using the gaze at speech onset, even though gaze changes mid-command. Try `--platform mac` for the empty platform plan, `--format hud` for a text view or `--format i3bar` for a finite status stream. The HUD and bar omit payloads. Default JSON can contain transcripts and other private data.

`bench/check-package.sh` builds both archives, checks the wheel for lab files and models, installs it in isolation and exercises the app and source tests. It also rebuilds with stale Python and QML files left in the build directory and compares the application files with the clean wheel. To keep the tested files, pass a new output directory such as `bash bench/check-package.sh dist/0.4.0a4`. It receives the wheel, source archive and `SHA256SUMS` after verification.

## Gaze calibration paths

Run `OPENBLAS_NUM_THREADS=1 python -m bench.pursuit --seeds 64` to [compare the moving light, a nine-point grid, a spiral, a figure eight and the previous routine](../docs/live-validation.md#choosing-the-path). The simulator exercises the desktop guide and fit without opening a camera or reading personal calibrations. Each method is evaluated at the same 300 unseen positions per run. The continuous paths try a delay estimated from head and iris motion (`auto`) and a missed 1.2-second section (`miss`). The spiral also tries fixed corrections of 0 and 160 ms. The loop run with blinks tests its own recovery. These are experiments with synthetic observations.

## Fixture and configuration tools

```bash
python -m bench emit 100 target agent
python -m bench emit 120 onset --utterance 7
python -m bench emit 750 final pause --utterance 7
python -m bench calibrate < bench/examples/example-calibration.jsonl
python -m bench replay --config bench/examples/profiles.toml --profile bench --set gaze.samples=2 < bench/examples/example.jsonl
python -m bench chime approval > .lab/approval.wav
```

The default configuration is [example.toml](examples/example.toml). Pass `--config` to try [profiles.toml](examples/profiles.toml) or your own lab file. The lab ignores the desktop’s default path. To inspect changes, run `ambient config diff --config bench/examples/profiles.toml --profile cautious`.

`calibrate` estimates yaw centers from at least five samples per output and rejects overlapping fixations. It prints a TOML proposal. Keep the candidate in its own file. This classifier has no effect on the desktop’s two-dimensional gaze calibration. `chime` writes a WAV for `armed`, `cancel`, `confirm` or `approval`.

### Replay events

Pipe JSON lines into a single replay process in timestamp order. Times are milliseconds. The supervisor owns a private socket and starts a fresh router for each recording. An utterance ID must match between onset and final. After numbering begins, use strictly increasing IDs.

| Events | Effect in replay |
| --- | --- |
| `level 0–4`, `profile NAME` | Reset state. Levels 0 and 1 suppress previews. Switching profiles retains command-line overrides and speech numbering. |
| `yaw`, `focus` | Supply yaw in degrees as a string. By default three stable samples enable explicit focus. |
| `whistle`, `wake`, `hotkey` | Arm the next onset for two seconds. Level 4 permits open listening by default in replay. |
| `onset`, `final` | Snapshot gaze and supply a transcript within five seconds. |
| `confirm`, `cancel` | Resolve a proposal such as typing or closing within three seconds, requiring fresh gaze at confirmation. |
| `target agent`, `approval ID` | Preview prompts or pending decisions. Use approve or deny as the armed transcript. No decision reaches an agent. |
| `gesture`, `code` | At level 3 or higher try `Thumb_Down` or `ambient://context/bench`. Use `None` or an empty code to release. |
| `input`, `notice`, `voice`, `playback` | Model notification suppression, verbal feedback and playback gating. |

For raw observations, `contour` takes `rise` or `fall`. Replay recognizes `arm`, `cancel`, `confirm` and `ignore` for `controls.rising` and `controls.falling`. Confirm applies to ordinary pending desktop requests. Exercise other [direct operations](../docs/whistles.md) in desktop Preview. Removing whistle from `triggers` disables both. `hand` accepts classifier labels. After an approval, supply two `None` samples followed by three `Thumb_Up` or `Thumb_Down` samples. An open palm cancels. Missing or uncertain classifications use `Unknown`. Long gaps require a new release. Decisions expire after ten seconds. The `cautious` example requires hotkey arming for voice decisions, disables gestures and confirms wake-triggered or open speech.

Set top-level `require_window = true` to require observed windows for moves, closes, scrolling and typing. Send `window` with `center=123` before speech and `center=` when empty. Changing the target invalidates the utterance or confirmation. Clear the old output before moving a container. Alternatively, `python -m bench emit 100 tree --stdin < snapshot.json` converts a saved i3 tree to one event. Each tree replaces all selections and uses local focus order, including floating children. Protect snapshots and emitted lines, which may include window titles.

### Scoring

```bash
python -m bench evaluate --strict --issues bench/examples/example-scored.jsonl
```

Label every event with `"expect": null` for silence or its exact expected preview object. With no files, the evaluator reads stdin. With several files or a shell glob, each receives a fresh router and one JSON summary. `--issues` writes line numbers and categories on stderr. Unlabeled lines affect state. Strict mode finishes all valid recordings and exits 1 for any mismatch or missing label. Invalid input or a wholly unlabeled recording exits 2. Unexpected previews include information messages and do not measure false activations per hour.

## Comparing candidate stacks

```bash
uv pip install -e '.[bench]'
python -m bench.assets integrated
# Explicitly download missing inputs if needed.
python -m bench.assets integrated --fetch
python -m bench.integrated "$LAB"
python -m bench.whistle .35 --rising
python -m bench.calibration
```

`python -m bench.assets --help` lists trial groups. The [lab manifest](assets.json) and [desktop manifest](../ambient/assets.json) pin sizes and SHA-256 digests. Checks leave different files untouched. Review model licenses before redistribution. Additional audio trials may require eSpeak and FFmpeg.

See [offline coverage](coverage.md), [optional recordings](recordings.md) and [measurement notes](../docs/research/benchmarks.md) for endpoint comparisons, sustained load, alternate gaze methods and the original feasibility work.

### Small gaze movements

```bash
python -m bench.fixation
python -m bench.assets vision --directory .lab --fetch
python -m bench.fixation --portrait .lab
```

The first command is device-free. It measures noise during a hold, readiness and error after switching to a neighboring target. **Gaze p95** measures movement per camera frame. **Ring p95** measures movement per 60 Hz display tick, including the ticks between camera frames. **Ring px/s** gives the total distance traveled per second over a stationary target. The optional portrait trial runs the face detector on a public image with added noise around the eyes. Only the asset command with `--fetch` downloads files. All desktop coordinates are synthetic. See the [comparison with the previous alpha](../docs/live-validation.md#repeatable-filter-checks).

### Hand tracking

```bash
python -m bench.assets vision --directory .lab --fetch
python -m bench.hands .lab --fps 20
```

The second command uses the desktop video tracker without opening a camera. It moves the thumb fixture and its reflection through 660 frames at four sizes. Check missing or extra hands and uncertain sides, then compare the raw and smoothed joint movement on the stationary clips. The sweep reports how far the drawn joints trail the raw observations in a 960 × 540 frame. The fps argument sets sample timestamps. Use the counter in **Calibration → Hands** to measure live throughput. Test with your own camera before drawing conclusions about real poses.

### Whistle trials

`python -m bench.whistle_trials` runs seeded glides, steady tones, jumps, reversals, short notes and noise through the shipping detector. It uses neither microphone nor speakers. The optional examples are the HQ previews of eight CC0 Freesound clips, decoded to 16 kHz mono by FFmpeg. The first two contain an [upward glide by lbrito](https://freesound.org/people/lbrito/sounds/809415/) and a [downward glide by SalutanisOrkonus](https://freesound.org/people/SalutanisOrkonus/sounds/677125/). Compare them with [separated notes by 833510117](https://freesound.org/people/833510117/sounds/789967/), [a reversal by CressieCres](https://freesound.org/people/CressieCres/sounds/498167/) and [a trill by dland](https://freesound.org/people/dland/sounds/74388/). Listen for the difference between esperar’s [separated high–low–high](https://freesound.org/people/esperar/sounds/170817/), [joined low–high–low](https://freesound.org/people/esperar/sounds/170811/) and [sliding call](https://freesound.org/people/esperar/sounds/170816/). These are examples of shapes, without labels for intent.

```bash
python -m bench.assets whistles --fetch
python -m bench.whistle_trials --clips .lab
python -m bench.melodies --all-shapes --clips .lab
python -m bench.melodies --all-shapes --quick --clips .lab
```

The melody replay varies pitch, duration, spacing, drift, vibrato, noise and block alignment. Try `--mode melodies` to suppress glides or `--low 500 --high 5000` to test a wider band. The synthetic generator needs enough room to transpose all the starter tunes. Each public clip is replayed with 64 block alignments and a second of silence for the final pause. These shifts of the same performance are a timing check, not independent trials. The script also accepts the ESC-50 options below.

For a background challenge, [Karol J. Piczak’s ESC-50](https://github.com/karolpiczak/ESC-50/tree/33c8ce9eb2cf0b1c2f8bcf322eb349b6be34dbb6) has 2,000 five-second clips from 50 classes in five folds. The full dataset is CC BY-NC 3.0. Use it only for appropriate noncommercial research. The optional download is about 646 MB. The script verifies the archive digest before reading WAVs in place and starts each clip with a fresh detector. Use folds 1 and 2 for development, then `--folds 3 4 5` for evaluation. Triggers here measure confusion with selected sounds, not activations per hour at a desk.

```bash
mkdir -p .lab/whistles
curl --fail --location 'https://codeload.github.com/karolpiczak/ESC-50/zip/33c8ce9eb2cf0b1c2f8bcf322eb349b6be34dbb6' --output .lab/whistles/esc50.zip
python -m bench.whistle_trials --esc50 .lab/whistles/esc50.zip --folds 1 2
```

### Backgrounds and competing sounds

To mix the example gestures with environmental sound, reuse the ESC-50 archive above. Each group of eight clips gets the six starter melodies and two glides in a seeded, shuffled order. These trials use whole-clip RMS including pauses. The dB values describe digital mixing levels, without a physical microphone or room. A single correct event must occur during the gesture or within the pause and two blocks of margin. The report separates a different active binding from an unassigned pattern, a miss, or a timing or extra-event problem.

For read speech, [LibriSpeech test-clean by Panayotov, Chen, Povey and Khudanpur](https://www.openslr.org/12/) is CC BY 4.0. The optional download is about 331 MiB. The script checks the archive digest, streams original 16 kHz FLAC clips in memory and never reads their transcripts. It tests standard notes, quick notes and quick notes with the wider band, each with glides enabled. The speech replay needs SoundFile in the lab environment.

```bash
python -m bench.whistle_conditions --esc50 .lab/whistles/esc50.zip
python -m bench.whistle_conditions --esc50 .lab/whistles/esc50.zip --quick
uv pip install soundfile
curl --fail --location 'https://www.openslr.org/resources/12/test-clean.tar.gz' --output .lab/whistles/test-clean.tar.gz
python -m bench.whistle_conditions --speech .lab/whistles/test-clean.tar.gz
```

### Speaking after a whistle

Use the [integrated model set](assets.py) and the lab environment to replay a rising glide or an up–down melody followed by 11 commands and 11 other phrases. The melody is assigned to Speak once for this trial. The simulator discards the next read before arming, resets the resampler, and sends fresh blocks through the desktop speech path. It uses generated audio, without opening a microphone or touching the desktop.

```bash
python -m bench.voice_handoff .lab --verbose
python -m bench.voice_handoff .lab --espeak --gaps 0 128 256 384 512 --lag 2
```

`--lag` controls how many 32 ms device reads pass before the arm reaches the worker. Gaps run from the end of the example to the start of the synthesized clip, which can include initial silence. The onset measure is the time from the first 10 ms speech bin over 5% of peak RMS to the detector's onset block end. It only includes attempts that reached onset. Check the transcripts for unintended parses, particularly when speech starts during the closing pause. Counts exclude target checks, action permissions and confirmation.

### Accidental shortcuts during songs

Run `python -m bench.song_whistles --fetch` once to get 128 WAVs (312 MB) from [Queen Mary University of London’s MLEnd Hums and Whistles](https://mlenddatasets.github.io/hums_whistles/). Drop `--fetch` for local replays. The [pair manifest](song_pairs.json) lists file names, sizes and SHA-256 digests only. Each row pairs one hum with one whistle by the same participant for the same song. No demographic files are needed.

To reconstruct the sample, use the [benchmark labels and available WAVs at this revision](https://github.com/MLEndDatasets/HumsAndWhistles/tree/96d9a5a4ea06fb722518757428e43fc7637f5f92). For each song in lexical order, take the first available take for each interpretation in CSV order. Sort participants by SHA-256 of the UTF-8 string `184:{Song}:{Interpreter}` in ascending byte order. Take the first eight with both interpretations, skipping participants already selected for another song. The replay mixes channels to mono and resamples to 16 kHz. It counts clips with any detected pattern, at least one glide or a starter melody separately from the number of individual events. These people were performing music. A matching shape is a potential accidental command.

Use `--six-notes` on `bench.melodies` or `bench.whistle_conditions --esc50 …` to exercise the longer set. For example, `python -m bench.melodies --six-notes --mode melodies --seed 18400 --count 200` makes 200 trials for each binding. The six-note mixture challenge assigns one of eight melodies to each background, with glides disabled. Use `--quick` to change the examples and the recognition timing together.

For a separate group run `python -m bench.song_whistles --held --fetch` (149 MB). The [second manifest](held_songs.json) follows the same order, excludes all 64 participants above and takes seven new whistlers per song without requiring a paired hum. Neither manifest includes recordings or personal attributes.

### Whistle bends

Run the generated tests by themselves with `python -m bench.bends`. To reproduce the December 23 comparison, prepare the optional audio collections above and run

```sh
python -m bench.bends --count 500 --seed 18424 --examples .lab \
    --songs .lab/whistles/mlend --esc .lab/whistles/esc50.zip --folds 3 4 5 \
    --speech .lab/whistles/test-clean.tar.gz
python -m bench.bends --count 0 --quick --seed 18424 --examples .lab \
    --songs .lab/whistles/mlend --esc .lab/whistles/esc50.zip --folds 3 4 5
python -m bench.voice_handoff .lab --gestures arch --gaps 0 96 192 256 384 --lag 1
```

The first two commands count Arch and Dip only, with no melodies assigned. Quick notes shares the half-frame pitch reader and uses a different melody boundary. Each example is shifted by 0–504 samples in steps of 8. The gap in the third command starts at the end of the generated whistle. Its 128 ms release is part of that gap. See the [results and caveats](../docs/research/whistles.md#single-breath-bends).

## Spoken replies

The [audio results](../docs/research/audio.md#short-replies-and-reading-aloud) include setup, controls and limitations. This replay needs the desktop voice and speech models and eSpeak NG. It runs without opening audio devices.

```sh
python -m bench.replies
```

`bench.replies` times local synthesis and compares clean output against decoded words. Verify the [physical setup](../docs/live-validation.md#check-background-and-audio-controls) separately.
