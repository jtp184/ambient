# M0 measurements

## Synthetic whistle replay · 2026-12-21

Ryzen 5 5600X, Linux, NumPy 2.5.5. From the repo root run
`python3 bench/whistle.py .35 --rising` or omit the flag and supply
each threshold below. No capture or actions.

Each count is clips with a trigger out of 100 per condition. All settings
rejected all short (180 ms), noise-only and 440 Hz clips.

| Peak energy fraction | Steady | Rising | Noisy steady | Noisy rising | False alarms on 2 kHz tone | p50/p95 µs | frames/s | CPU % | RSS MiB |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| .80 |100|100|0|0|100|8.99/11.21|103345|.031|136.3|
| .45 |100|100|75|74|100|9.14/11.14|102539|.031|136.8|
| .35 |100|100|100|100|100|9.21/11.36|101412|.031|136.8|
| .35 rising only |0|100|0|100|0|9.20/11.31|101200|.032|136.8|

The detector requires eight consecutive 32 ms frames with enough energy in
three bins around a 1–4 kHz peak. Rising mode also requires a net increase
of three bins (~94 Hz) across those frames. Test sweeps rise 500 Hz/s.
Noisy clips use approximately 0 dB signal-to-noise ratio during the tone.

Latency and throughput cover frame processing after warmup. A trigger still
needs 256 ms of audio. CPU is percent of one core at real-time playback,
including loop overhead. Peak process RSS includes the preloaded fixtures.
Each row is one run. Small timing differences are inconclusive.

Try rising whistles first in consented room tests. The steady alarm is a
single frequency with varied noise. A rising electronic chirp could still
arm the system. These tuning clips cannot estimate false triggers per hour.
Test slower rises, speech, music and notification sounds on held-out sessions
before enabling any actions.

## CPU model replay on the same desktop

Run `python bench/models.py KIND DIRECTORY` in the bench environment with
espeak and ffmpeg on PATH. Python 3.12, NumPy 2.5.5. After one warmup,
each row repeats a single fixture. CPU uses the media clock, or 15 fps for face.

|KIND and unit|p50/p95 ms|units/s|CPU %|peak MiB|
|---|---:|---:|---:|---:|
|vad · Silero 32 ms|0.083/0.094|11870|0.26|83|
|wake · openWakeWord Jarvis 80 ms|1.79/1.92|570|2.18|230|
|face · MediaPipe still|6.85/7.26|145|11.01|186|
|asr · Vosk utterance|518/554|1.90|39.14|207|
|limited · same with five commands and unknown|22.9/25.0|43.49|1.71|175|
|tts · Piper first chunk|29.4/37.0|32.38|—|192|

Silero classified 32 of 42 frames as speech per cycle. Jarvis gave zero
positive frames in 500 on this one repeated negative. The 820×1024 portrait
returned one transform every time. Vosk transcribed espeak's “move this to
the left” as “the list at the left” on all 15 runs. Constraining recognition
recovered the words with a leading [unk] every time. Reject this output for
automation. Test broader speakers and negatives before changing that policy.
ASR includes recognizer construction and finalization. TTS excludes playback.

Estimated component sums for level 1 and 2 are 2.5% and 13.5% of one core
including whistle. These exclude capture, presence, IPC and concurrent load.

Use the Git-ignored `.lab/` directory for DIRECTORY.

- [vad.onnx](https://raw.githubusercontent.com/snakers4/silero-vad/master/src/silero_vad/data/silero_vad.onnx)
- [face.task](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task) and [face.jpg](https://storage.googleapis.com/mediapipe-assets/portrait.jpg)
- Unzip [Vosk small English](https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip)
- [piper.onnx](https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx) and [piper.onnx.json](https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json)

## Paired command replay and later vision stages

Run `python bench/commands.py DIRECTORY tiny base vosk` after unpacking
[sherpa-onnx models](https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models)
named sherpa-onnx-moonshine-{tiny,base}-en-int8.tar.bz2.
One Piper Lessac voice, 50 prompts including 20 workspace variants. Each
decoder heard the same waveforms within the run. The scorer lowercases and
strips sentence endings even for dictation. Piper varies across runs.

|Decoder|Digits only correct|With words correct|Wrong intent or payload with words|Rejected with words|Decode p50/p95 ms|
|---|---:|---:|---:|---:|---:|
|Moonshine tiny|24|36|2|12|21/26|
|Moonshine base|31|44|0|6|43/50|
|Vosk|23|39|2|9|363/407|

Carry Base forward for offline English testing. These are whole-utterance
times excluding endpointing, with no negative corpus. The grammar was tuned
on this vocabulary. No evidence yet for safe automatic execution.

Additional models.py runs, 100 repeats each, some concurrent with ASR tests.

|Kind|Result each time|p50/p95 ms|Peak MiB|
|---|---|---:|---:|
|gesture|Thumb_Up|17.90/18.75|186|
|qr|bench context on clean synthetic 1080p frame|1.08/1.13|38|
|object|first three labels all cat|190/220|231|

At 10 Hz gestures used 18.26% of one core. QR at 2 Hz used 0.22%.
Level 3 component sum is roughly 32% before capture, iris and focus.
Keep object detection on demand. Repeated labels need filtering before use.

- [gesture.task](https://storage.googleapis.com/mediapipe-models/gesture_recognizer/gesture_recognizer/float16/1/gesture_recognizer.task) and [thumb.jpg](https://storage.googleapis.com/mediapipe-assets/thumb_up.jpg)
- [object.tflite](https://storage.googleapis.com/mediapipe-models/object_detector/efficientdet_lite0/int8/1/efficientdet_lite0.tflite) and [pets.jpg](https://storage.googleapis.com/mediapipe-assets/cats_and_dogs.jpg)

## Integrated replay

`python -m bench.integrated DIRECTORY` passes a public still through shared
memory to a spawned face worker. Three yaw estimates (+1.85°) selected
center. A generated rising whistle fired after 256 ms. Each phrase reuses
that trigger, with Silero onset, known clip end and Moonshine Base decoding.
All five commands produced the intended preview. Of eleven noncommands,
“type of material” produced a typing preview. This is an armed challenge
set, not an estimate of room false triggers. Timing uses a simulated clock.

With a separate confirmation event required for typing and closing, the
ambiguous phrase requested confirmation. No negative reached a direct
action. Only three positives survived regenerated audio (“Roald Dahl” for
scroll down and a trailing comma on pause). Fix synthesis noise parameters
for subsequent paired runs and retain varied speech for robustness tests.

## Streaming comparison and pre-roll

With both Piper noise scales set to zero, run
`python bench/commands.py DIRECTORY base parakeet nemotron` and
`python bench/commands.py DIRECTORY nemotron --preroll 480`.
Unpack these [ASR archives](https://github.com/k2-fsa/sherpa-onnx/releases/tag/asr-models)
under DIRECTORY. Streaming models receive 80 ms slices and 500 ms trailing silence.

|Decoder|Correct|Wrong accepted|Rejected|Total decode p50/p95 ms|
|---|---:|---:|---:|---:|
|Moonshine Base|45|1|4|40/48|
|sherpa-onnx-nemo-parakeet-unified-en-0.6b-int8-streaming-240ms|44|1|5|1556/1832|
|sherpa-onnx-nemotron-speech-streaming-en-0.6b-160ms-int8-2026-04-25|18|2|30|737/833|
|Same Nemotron with leading silence|43|0|7|1057/1147|

Nemotron often lost “type” and interpreted the payload as an action.
Test an in-memory pre-roll buffer before considering streaming. The measured
times are unpaced wall times for all chunks including flush. They do not
measure the delay after the last spoken word. Models use library thread defaults.

Kokoro English v0.19 failed tokenization in this environment. With
[kokoro-int8-multi-lang-v1_0](https://github.com/k2-fsa/sherpa-onnx/releases/download/tts-models/kokoro-int8-multi-lang-v1_0.tar.bz2)
and its US lexicon, models.py kokoro generated a full sentence in
1939/2211 ms p50/p95 (433 MiB peak, two threads, competing CPU work).
Prefer Piper for the next demo. Measure equivalent streaming callbacks
in isolation before making a final comparison.

## Calibration simulation

`python bench/calibration.py` simulates three monitors spaced 25° apart,
4° Gaussian yaw noise and 13° gradual drift. 15% of click labels are
redrawn uniformly. Across 30 seeds of 1,000 independent observations, fixed
centers averaged 836 correct and 60 wrong. Updating a labeled center by 5%
of the residual only within 10° averaged 994 correct and 0.43 wrong.
20% gave similar results. Remaining observations abstained. This deliberately
favorable drift model omits posture jumps and correlated mistakes. Keep
implicit updates offline until tested with real calibration sessions.

## Text-only intent comparison

With loopback Ollama on port 16549 and qwen2.5:0.5b installed, run
`python -m bench.intent`. The installed runtime rejected qwen3:0.6b as
requiring an upgrade, so this is an older sub-billion parameter baseline.
Temperature zero, CPU, JSON enum, one warmup. Labels exclude dictation
payloads. The grammar recovered 50/50 clean action labels and ignored
9/10 negatives before confirmation gating. The model recovered 24/50 and
ignored 0/10 negatives (positive p50/p95 804/1198 ms). In particular,
“type pause” became pause. Keep the model out of action routing. This
single prompt says little about other models or paraphrase handling.

## Clean installation check

After the tables above, the grammar began accepting trailing commas on
commands. With fixed synthesis, the integrated replay now accepts “Pause,”,
for 4/5 correct direct previews, one missed “scroll down” (decoded as
“Prodel”), ten ignored negatives and one confirmation request. Historical
50-command tables predate the punctuation change. No actions were executed.

## Causal speech boundaries

Run `python -m bench.endpoints .lab` and repeat with `--espeak`. Each row
uses identical synthesized waveforms across four conditions. Known boundaries
feed the original clip to Moonshine Base. The other conditions feed Silero
32 ms frames, starting at probability ≥0.5 and ending after ten frames below
0.35. The buffer includes only frames preceding the first detection.
Scores compare parsed actions and normalized payloads across 50 commands.

|Voice|Known|0 ms history|128 ms|480 ms|480 ms offset p50/p95|
|---|---:|---:|---:|---:|---:|
|Piper Lessac|46|44|48|47|268/347 ms|
|eSpeak en-us|28|19|24|31|81/126 ms|

Offsets add measured decode time to the simulated endpoint relative to
the end of the generated file. Trailing silence differs across voices.
These are not mouth-to-action latencies. At 480 ms, Piper missed two and
proposed one incorrect dictation. eSpeak missed sixteen and proposed three
incorrect dictations. Each voice also produced a typing proposal for one
of eleven negative phrases. No wrong direct actions appeared in these runs.

Updated `python -m bench.integrated .lab` feeds a synthetic whistle, silence
and speech sequentially. It uses a portrait repeated at 96 ms intervals
and runs ASR only after a detected endpoint. With 480 ms history the demo
recovered all five commands including scroll down. This small subset
overlaps the tuning corpus. Keep the confirmation gate.

## Concurrent CPU replay

Run `python -m bench.load .lab --seconds 10`. Each level starts fresh
processes, warms them up and schedules jobs against the same monotonic
clock. Each line of stdout is a JSON report with per-model p95 runtime,
process peak RSS, CPU and missed deadlines. CPU is summed across workers
relative to one logical core. A deadline is the next scheduled frame time.

|Level|Additional load|Combined CPU|Jobs|Missed|
|---|---|---:|---:|---:|
|1|Silero and whistle every 32 ms, Jarvis every 80 ms|3.21%|749|0|
|2|Face at 15 Hz|15.87%|899|0|
|3|Gestures at 10 Hz and QR at 2 Hz|35.65%|1019|0|
|4|Moonshine Base every two seconds|37.98%|1024|0|

At level 4, p95 runtimes were 8.6 ms for face, 19.5 ms for gestures
and 52.4 ms for ASR (only five decodes). One short desktop run on fixed
inputs cannot establish a sustainable budget. Capture, interprocess frame
delivery, presence, iris, routing and feedback were excluded. Level 4
uses periodic whole commands as a proxy for open listening.

## Paired whistle contours

Run `python -m bench.contours`. A 600 Hz upward step after 120 ms
triggered the original endpoint comparison in 100/100 noisy clips.
Requiring monotonic pitch and limiting adjacent changes to two FFT bins
rejected all 100 steps. The new detector identified 300/300 clean, noisy
or faster rises and 100/100 noisy falls. Neither detector fired on the
600 other synthetic negatives. The integrated replay kept all five
direct commands and one ambiguous typing proposal. The sweeps are idealized.
Smooth electronic chirps, vibrato and real room acoustics remain untested.

### Two-minute follow-up

`python -m bench.load .lab --seconds 120 --levels 4` completed 12,300
scheduled jobs across seven processes with no missed frame deadlines.
Summed CPU was 38.56% of a logical core. The 60 Moonshine decodes had
54.1 ms p95 runtime, gestures 19.5 ms and face 9.0 ms. This repeats the
same in-memory workload and original whistle baseline as the 10 s run.
No live devices, end-to-end deadlines or thermal measurements were involved.

## Selecting an object by point

Run `python -m bench.objects .lab` with the earlier pets image and int8
model plus [efficientdet_lite0.tflite](https://storage.googleapis.com/mediapipe-models/object_detector/efficientdet_lite0/float32/1/efficientdet_lite0.tflite)
and [efficientdet_lite2.tflite](https://storage.googleapis.com/mediapipe-models/object_detector/efficientdet_lite2/float32/1/efficientdet_lite2.tflite).
One warmup and 20 timed runs include inference, result conversion and
five normalized point lookups. Four points are on animals and one on
background. Filtered runs set minimum score 0.45 and at most 20 results
in the detector. Every lookup abstains on ambiguous or empty coverage.

|Model|Returned boxes|Correct animal points|p50/p95 ms|
|---|---:|---:|---:|
|Lite0 int8, unfiltered|1958|2/4|187.8/203.6|
|Lite0 int8, filtered|4|2/4|29.7/31.7|
|Lite0 float32, filtered|4|4/4|28.9/30.3|
|Lite2 float32, filtered|2|2/4|88.5/93.6|

All abstained on background. Both int8 trials called the dogs cats.
Lite2 abstained on both dogs. Start with filtered float32 Lite0 for
further testing. These are repeated observations of a single photo.
A labeled point inside a bounding box does not establish a hand grasp.

## Sentence feedback loopback

`python -m bench.feedback .lab` sends one verbal notice through Piper and
decodes each resulting sentence with Moonshine Base in memory. The replay
clock advances by the duration of each chunk. All three returned nonempty
text, zero became agent prompts during playback, and the first simulated
utterance after playback reached the prompt preview. A sample run used
0.242 s of synthesis, resampling and decoding for 2.98 s of audio after
model loading. No speaker was opened. Acoustic echo tails remain untested.

## Shared frame scheduling

`python -m bench.vision .lab` uses one shared RGB buffer for three spawned
workers. Face, hands and QR receive frames at minimum intervals of 66, 100
and 500 ms respectively. Each submission waits for scheduled results before
clearing the buffer. Levels below 3 stop hands and QR. Below 2 the pool
stops all three and unlinks the buffer. No camera is opened.

A 60-frame unpaced run with 100 ms simulated spacing took 19.5/21.2 ms
p50/p95 per submission after warmup. The portrait with embedded QR yielded
+1.75° yaw and bench context. The resized hand fixture yielded Thumb_Up
with no face. No workers remained at level 0. Measurements include copying
and IPC but exclude worker startup, camera capture and decoding.

## Paired wake phrase challenge

Install the bench extra and put [hey_jarvis.onnx](https://github.com/livekit/livekit-wakeword/releases/download/v2.2.0/hey_jarvis.onnx)
in .lab. Run `python -m bench.wake .lab`. Both engines received the
same 80 ms PCM frames. The [LiveKit 2.2.0 client](https://github.com/livekit/livekit-wakeword/tree/v2.2.0/client/python)
uses its own model. The comparison uses the existing openWakeWord 0.4.0
Jarvis model. Each engine resets per clip. A hit means any score in
the clip met the threshold. Four positive and twelve negative phrases
were generated by two voices, clean and with Gaussian noise.

|Engine|0.25 hits / false|0.50 hits / false|0.75 hits / false|Frame p50 / p95 ms|
|---|---|---|---|---|
|openWakeWord|12 / 15|10 / 9|10 / 7|1.88 / 2.01|
|LiveKit|16 / 8|11 / 6|9 / 2|0.88 / 3.77|

Denominators are 16 positives and 48 negatives. At 0.5 both accepted
every “hey jervis” variant and all eight Piper positives. LiveKit
detected only three eSpeak positives. Scores are not calibrated across
models. These concentrated confusers cannot estimate room false alarms
per hour. Keep activation separate from approval and repeat with human
speakers before choosing thresholds.

## Matched appearance-based gaze models

Run `python -m bench.gaze .lab` with the existing portrait and landmark
task plus [mobileone_s0_gaze.onnx](https://github.com/yakhyo/gaze-estimation/releases/download/weights/mobileone_s0_gaze.onnx)
and [resnet50_gaze.onnx](https://github.com/yakhyo/gaze-estimation/releases/download/weights/resnet50_gaze.onnx).
The [upstream inference code](https://github.com/yakhyo/gaze-estimation/blob/main/onnx_inference.py)
defines RGB normalization and the 90-bin angle convention. Both CPU
sessions use two intra-op threads and identical 448-pixel inputs.
40 warmed calls include resizing and angle decoding. The face crop is
a square 1.2 times the larger landmark extent. Four variants move its
center by 4% of the crop width in either direction on each axis.

|Model|p50 / p95 ms|Estimated CPU for 10 Hz|Max yaw / pitch change from shifting crop|
|---|---:|---:|---:|
|MobileOne S0|14.3 / 15.8|28.8%|1.58° / 6.93°|
|ResNet50|140.7 / 142.9|281%|3.88° / 2.42°|

CPU is demand relative to one logical core. ResNet50 already exceeds
the 100 ms wall budget per frame at 10 Hz. On horizontal reflection,
MobileOne yaw changed from +1.35° to −1.36° but pitch changed by 5.73°.
ResNet50 returned nearly identical positive yaw (+14.81° and +14.83°).
Avoid relying on either model for actions until axis conventions, crop
stability and accuracy are checked on labeled users. A single portrait
has no gaze ground truth. Keep MediaPipe head pose as the monitor baseline.

## Region calibration stress test

`python -m bench.regions` fits an affine map to 45 synthetic observations
at nine locations per display. Each condition uses 50 seeds and 500 unseen
targets per seed. The simulated wide and portrait displays span 48×20°
and 18×32° respectively. Independent noise has a 1.5° standard deviation.
The drift challenge adds +1° horizontally and +4° vertically after fitting.
A guard rejects predictions near any boundary using the 90th percentile
of absolute leave-one-out errors on each axis.

Percentages below use all 25,000 drifted targets per display as denominator.
Each cell shows correct / wrong / withheld.

|Map|Wide|Portrait|
|---|---|---|
|3×3|38.95 / 41.70 / 19.36|49.66 / 34.46 / 15.88|
|Guarded 3×3|7.93 / 9.29 / 82.78|8.00 / 2.85 / 89.16|
|Guarded thirds along long axis|48.99 / 0.45 / 50.56|31.01 / 8.46 / 60.53|
|Same thirds after recentering|56.06 / 0.38 / 43.55|43.93 / 0.52 / 55.55|

The last row uses a separate nine-sample fixation at the known center.
This directly compensates for the constant offset in this simulation.
Real drift can vary with posture and position. Without drift, recentering
slightly increased error on both displays. Test coarse thirds with explicit
recalibration first. Keep region estimation out of action routing.

## Wake-to-command timing

Run `python -m bench.address .lab` using LiveKit Jarvis, Piper, Silero
and Moonshine Base. The adapter preserves every PCM sample when translating
32 ms input frames to 80 ms model calls. The synthetic trial pairs
“pause” and “move this to the left” with each of four prefixes, either
as one sentence or as two clips with 400 ms extra silence. The cautious
profile requires confirmation for every wake-triggered OS command.

|Frames delivered to VAD|Immediate Jarvis proposals / 2|Paused Jarvis proposals / 2|Unwanted proposals / 12|
|---|---:|---:|---:|
|Start immediately after detection|1|0|2|
|Skip 64, 128 or 192 ms (each)|0|2|2|
|Replay up to 1,216 ms history, require transcribed prefix|0|2|0|

All rows produced zero direct actions. Both unwanted proposals followed
“hey jervis” with a pause. The buffered trial waits for 800 ms of silence
and matches the transcribed wake phrase before parsing. It rejected the
confuser but rendered immediate “hey jarvis” as “Hagearvis” twice. Its
onset for already buffered speech uses the trigger timestamp. This tiny
single-voice trial does not select a production strategy. Prefer explicit
arming until a held-out test addresses both timing and near-miss errors.

## Desktop gaze signals · 2026-12-22

Used the centered head position from [Schmitz, Sloan and Einhäuser, *Database of Webcam Photos Recorded in Videoconference-like Settings*](https://doi.org/10.5281/zenodo.6045494) (2022, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)). Extracted numeric eye and pose measurements locally from 168 full images. No source photos are included. The targets form three rows of seven positions. Count each step between neighbors as one unit on either axis. These are nominal grid distances. Physical monitor size and the app’s pixel thresholds do not enter this comparison.

Fit each person separately with the nine locations in columns 0, 3 and 6. Score the other twelve positions, including out-of-range estimates. The baseline selected among head angles, iris offsets, both or both with position, apparent eye separation and roll. The extension offered one more choice with lid coordinates, aperture and a contrast centroid from each aligned eye patch, averaged across eyes. Selection used leave-one-fixation-out errors on the nine training points with the same two ridge penalties. Participants 1–4 on day 1 informed feature choice. Participants 5–8 on day 2 were set aside for the comparison.

| Subset | Candidate set | Median distance | Mean | 90th percentile |
| --- | --- | ---: | ---: | ---: |
| Development, 48 checks | Baseline | 0.510 | 0.573 | 1.078 |
| Development, 48 checks | Extended | 0.433 | 0.463 | 0.849 |
| Held out, 48 checks | Baseline | 0.592 | 0.751 | 1.202 |
| Held out, 48 checks | Extended | 0.457 | 0.535 | 0.964 |

The extended candidate improved the median for two held-out participants, was unchanged for one and worse for one. Two estimates for participant 8 exceeded the live feature range. Keep per-person selection and a separate accuracy check. This small still-photo comparison cannot measure live jitter, behavior after a posture change or pointer accuracy at a specific desk.

### Camera framing

Placed the [MediaPipe portrait fixture](https://storage.googleapis.com/mediapipe-assets/portrait.jpg) at seven horizontal positions on a synthetic 1920 × 1080 background. With about 52 source pixels between eyes, the face reader returned usable observations at zero positions over the full frame and seven with a center crop near 1080 × 1080. With about 43 pixels between eyes, the center crop yielded zero, and a crop near 768 × 768 yielded five. This supports starting with Center and offering Wide and Close during alignment. The tighter view can lose faces near the sides. All counts are for one resized image and measure detection only.

### Spoken phrases

Ran generated English speech through the desktop Silero and Moonshine Base pipeline. With 600 ms of leading silence, one Piper rendering of “scroll down” was recognized as “pro down” across 16, 44.1 and 48 kHz inputs. In follow-up probes at 16 kHz (four Piper clips with 300/450/600/720 ms of leading silence and one eSpeak clip with 600 ms), “scroll down here” and “focus on this window” matched five times each. “Move the page up” matched four times. The desktop suggests these longer exact phrases and rejects unrelated near-matches. A phrase starting with “type” can still be interpreted as dictation. Keep typing disabled by default and review text before sending it.
