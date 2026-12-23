# Research: Audio Input and Output

Status: desk research, December 2026. The figures are directional (mostly from vendors or self-published sources) and will be checked in M0.

Mic sources: the 2K webcam's built-in mic (not yet connected) and the laptop's mic. The desktop currently only has onboard ALC887 analog inputs. No far-field array is planned, so expect worse audio quality at the bench than at the desk.

## Pipeline shape

```
mic → ring buffer (in memory only) → VAD (Silero) ─┬→ wake word (openWakeWord)
                                                   ├→ whistle detector (DSP)
                                                   └→ [armed] ASR (streaming) → intent router
```

VAD and whistle detection are cheap and can run continuously. Wake word detection is cheap. ASR only runs after something arms it (wake word, whistle, gesture, hotkey), unless you've raised the attention level to "open listening."

## Voice activity detection
- **Silero VAD** (ONNX, ~2 MB, under 1 ms per 30 ms chunk on CPU) is the de facto standard. Use it to gate everything heavier.

## Wake words
- **openWakeWord**: desktop/server-oriented, ONNX/TFLite, pre-trained models plus custom training. The official training notebook has bit-rotted; community notebooks and local tools (e.g. `openwakeword-train`) work around this.
- **microWakeWord**: aimed at microcontrollers. Not needed here.
- **livekit-wakeword**: built on openWakeWord and claims far fewer false positives (0.08 vs 8.5 per hour, in their own benchmark). Worth evaluating because false triggers are an anti-goal.
- Plan: train one custom wake word with synthetic TTS positives plus **your own room's negatives** (recorded with opt-in debug capture). That is the main lever for cutting false positives.

## Whistle recognition
- No maintained library. The standard method: FFT on short frames, find the peak in the 1–4 kHz band, require it to last at least ~250 ms, and adapt the noise floor (rUNSWift's RoboCup detector is the reference).
- It is cheap enough to run all the time on a desktop CPU (rUNSWift's cost was on a NAO robot's weak CPU).
- **Opportunity:** whistles carry pitch, so they can be *vocabulary* and not only a trigger: rising pitch = scroll up, falling = scroll down, two short = confirm, a melody = a passphrase (see ebezzam/melody-detection). This is a distinctive Ambient feature.
- A CNN classifier (bit-bots) can be added later if DSP false-positives (kettle, birds, TV) become a problem.

## Speech recognition (ASR)
| Model | Notes |
|---|---|
| **Moonshine v2 (streaming)** | Built for low latency on edge devices. Vendor reports Tiny at ~34 ms vs Whisper Tiny at 277 ms; Medium at 6.65% WER vs Whisper Large v3 at 7.44%. Top candidate. |
| **Parakeet (parakeet.cpp)** | Reported ~27× faster than whisper.cpp turbo on CPU. Strong accuracy. |
| **NVIDIA Nemotron Speech Streaming (int4)** | Named the best on-device streaming option in an April 2026 survey of 50+ configurations. ~8.2% streaming WER, faster than real time on CPU. |
| whisper.cpp / faster-whisper | Mature, but its 30 s window design adds latency. Use as a fallback or for re-transcribing longer dictation. |

- Command-and-control phrases are short, so latency matters more than long-form WER. The intent router can also use **constrained decoding / keyword boosting** for the command vocabulary.
- Two ASR roles: (1) a short command after arming; (2) long dictation into an agent prompt. These may use different models.

## Audio output
### Policy (from the interview)
Silent by default. Verbal mode is a switch. Feedback is mainly non-verbal: chimes, a status light, or an on-screen HUD.

### TTS
| Engine | CPU behavior |
|---|---|
| **Piper** | Much faster (~32× real-time warm on a Mac CPU; real-time even on a Pi 4), with a small footprint. |
| **Kokoro-82M** | Better voice quality, still faster than real time on CPU (~10× warm), ~2.5 GB RAM, and slower to the first audio. |

Recommendation: Piper for confirmations and short replies, Kokoro optional for longer agent read-backs.

### Duplex modes
- **Half duplex (default):** mute ASR while TTS plays, so Ambient doesn't hear itself.
- **Barge-in:** keep VAD running during TTS and stop playback when you speak. With a webcam mic and speakers (no headset) this needs echo cancellation; the PipeWire `echo-cancel` module (WebRTC AEC) is the cheapest route on Linux.
- **Full duplex:** only worth doing with a headset. Deferred.

### Generation speed and LLM harness hooks for TTS
- Stream LLM output sentence by sentence into TTS, so speech starts before the whole reply is generated.
- Agent hooks (e.g. Claude Code's `Notification` / `Stop` hooks) publish to the Ambient bus. Ambient decides **whether** to speak based on verbal mode and the focus estimate, and **what** to speak by summarizing tool output to one line rather than reading it out.

## Sources
- [openWakeWord / microWakeWord in 2026 (overview)](https://dev.to/buguatec/how-to-get-a-wake-word-model-in-2026-3amo)
- [Home Assistant wake word approach](https://www.home-assistant.io/voice_control/about_wake_word)
- [openwakeword-train](https://community.home-assistant.io/t/tool-openwakeword-train-train-your-own-wake-words-locally-tts-examples-real-mic-negatives-onnx-tflite-export/1026289)
- [livekit-wakeword](https://github.com/livekit/livekit-wakeword)
- [rUNSWift whistle detection](https://github.com/UNSWComputing/rUNSWift-2015-release/wiki/Whistle-Detection)
- [bit-bots whistle detection](https://github.com/bit-bots/whistle_detection)
- [melody-detection](https://github.com/ebezzam/melody-detection)
- [Whistle detection notes](https://dercuano.github.io/notes/whistle-detection.html)
- [Moonshine v2](https://arxiv.org/html/2602.12241v1)
- [Moonshine benchmarks](https://moonshine-voice.readthedocs.io/en/latest/using/benchmarks/)
- [parakeet.cpp on CPU](https://localai.io/blog/parakeet-cpp-asr-on-cpu/)
- [On-device streaming ASR survey (Apr 2026)](https://arxiv.org/html/2604.14493v2)
- [TTS speed benchmark (Mac CPU)](https://5uck1ess.github.io/tts-bench/mac-default/speed.html)
- [Piper vs Kokoro](https://www.codesota.com/text-to-speech/piper-vs-kokoro)
- [Picovoice TTS benchmark](https://picovoice.ai/docs/benchmark/tts/)

## Short replies and reading aloud

Ambient uses eSpeak NG for English pronunciation. For a quick system voice
it can produce the waveform itself. For neural reading, the optional
[sherpa-onnx conversion](https://k2-fsa.github.io/sherpa/onnx/tts/all/English/vits-piper-en_US-libritts_r-medium.html)
of [Piper LibriTTS-R medium](https://huggingface.co/rhasspy/piper-voices/blob/main/en/en_US/libritts_r/medium/MODEL_CARD)
provides 904 speaker IDs at 22.05 kHz. The app fetches the int8 release
and verifies the model and token table individually. It uses the
[external phoneme interface for sherpa-onnx 2.0.4](https://github.com/k2-fsa/sherpa-onnx/blob/v2.0.4/python-api-examples/test-offline-tts-piper-phonemize.py).
The older example relying on the bundled eSpeak data produced empty
audio in this version.

Run this after getting the voice and speech groups. It opens no audio device.

```sh
OPENBLAS_NUM_THREADS=1 python -m bench.replies --speakers 0 1 2 3 12 21 33 77 100 223 343 444 577 654 787 826 903
```

One CPU run loaded the model in 1.10 s. Rendering took 0.19–0.21 s per
second of output. The mean for two short prompts ranged from 173 to 244 ms
by speaker versus 8 ms for the system voice. This excludes process startup,
audio device latency and room acoustics. Moonshine Base transcribed all
five rendered lines exactly after case and punctuation normalization for
IDs 21, 77, 100, 223 and 826. The other sampled IDs scored two to four.
This is a small preset selection experiment on clean synthetic English.
Generation can vary and a human listening test is still needed.

## Dictation boundaries

The [Notes replay](../../bench/notes.py) compares the same Moonshine Base int8 decoder on entire clips and on the bounded phrases sent by the desktop. Use the [lab instructions](../../bench/README.md) to obtain the verified LibriSpeech test-clean archive and install the desktop voice group. The replay reads files in memory.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 python -m bench.notes .lab/whistles/test-clean.tar.gz
```

The first five clips per speaker in archive order gave 200 clips, 40 speakers and 4,090 reference words. The metric is total word edit distance divided by total reference words after lowercasing, removing apostrophes and tokenizing on non-alphanumerics. Every phrase in a clip is decoded and the words rejoined, as in continuous mode.

| Input to the decoder | Parts | Long-phrase splits | Word errors | Word error rate |
| --- | ---: | ---: | ---: | ---: |
| Entire clip | 200 | 0 | 170 | 4.16% |
| 320 ms pause | 365 | 42 | 194 | 4.74% |
| 576 ms pause | 285 | 79 | 206 | 5.04% |
| 896 ms pause | 261 | 100 | 224 | 5.48% |

Whole clips had one empty transcription. All segmented cases returned some text for every clip. The 320 ms setting had the lowest error of the three pause settings and the most fragments. The desktop starts at 576 ms to leave space for pauses in one-phrase mode. It can be shortened in Notes. Long phrases look for a brief pause after 7.68 s and split by 9.984 s, including any pre-roll. Check the join when warned.

The median decoder call took 165 ms and p95 was 474 ms in this run, counting identical audio only once per clip. Those times exclude microphone buffering, silence detection and UI delivery. This is a small read-speech sample, with clean clip boundaries and no physical microphone. It does not estimate recognition on spontaneous speech or the likelihood of an unwanted desktop action.
