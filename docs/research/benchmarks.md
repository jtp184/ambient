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

Place these inputs outside Git in DIRECTORY.

- [vad.onnx](https://raw.githubusercontent.com/snakers4/silero-vad/master/src/silero_vad/data/silero_vad.onnx)
- [face.task](https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/1/face_landmarker.task) and [face.jpg](https://storage.googleapis.com/mediapipe-assets/portrait.jpg)
- Unzip [Vosk small English](https://alphacephei.com/vosk/models/vosk-model-small-en-us-0.15.zip)
- [piper.onnx](https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx) and [piper.onnx.json](https://huggingface.co/rhasspy/piper-voices/resolve/main/en/en_US/lessac/medium/en_US-lessac-medium.onnx.json)
