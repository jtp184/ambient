# A whistle vocabulary for Ambient

If you often whistle music, try Melodies only with one of the six-note shortcuts. Check that it is easy to repeat and that your everyday tunes remain unassigned. Keep a key available to turn the mic off. In the [song replay below](#other-people-whistling-songs), familiar music often produced rising and falling glides.

This is a December 2026 engineering evaluation. We have no measurements of the intended user, their microphone, room acoustics or effort. See [how to practice](../whistles.md) and the [replay instructions, source links and dataset terms](../../bench/README.md#whistle-trials).

## What the signs communicate

The [semiotic inspection](interaction-design.md) applies to sound as well as gaze. A line on the chart resembles the pitch movement. A live trace is evidence of the detector’s estimate. The shortcut attached to that trace is a learned convention. A live mic, a heard tune, a pending proposal and an action sent to the OS each need a different cue. In practice, even a perfect match has no effect outside the exercise.

- [Dowling and Fujitani’s melody memory experiments](https://doi.org/10.1121/1.1912382) and [Prechelt and Typke’s melody input system](https://doi.org/10.1145/376929.376978) motivate a transposable contour. A lookup system can rank possible answers. Ambient requires the entire sequence to match one configured action. Never infer intent from the closest tune.
- [Research on singing for computer input](https://uwspace.uwaterloo.ca/items/51e40f7c-9dac-41d4-b61a-3ef69ea6f118) reports considerable individual variation even after training. Singing is an adjacent task. Let people find a comfortable pitch band and timing, then check several attempts. A successful example does not establish repeatability.
- [Wobbrock, Morris and Wilson’s gesture elicitation study](https://cs.stanford.edu/~merrie/papers/SurfaceGestures_CHI2009.pdf) concerned surface gestures. Borrow its method by showing an effect and asking the person to invent a sound before offering the preset. Record agreement, recollection after a break and effort. A mirrored rise for scroll up and fall for scroll down is a hypothesis about mapping.
- [Glasgow’s earcon guidance](https://www.dcs.gla.ac.uk/~stephen/earcon_guidelines.shtml) concerns audio output. Keep reference tones brief and voluntary. Pair them with text and a visual contour. Avoid requiring an absolute pitch judgment or playing a potential trigger into an active microphone.

## How the detector decides

[Human whistle acoustics](https://pmc.ncbi.nlm.nih.gov/articles/PMC6784732/) motivate treating a scale and a glide differently. [Nandwana, Bořil and Hansen](https://www.isca-archive.org/interspeech_2015/nandwana15_interspeech.pdf) study spectral and temporal features for distinguishing speech from whistling. A whistle-like spectrum alone cannot identify a command.

[Pitch tracking](../../ambient/whistle.py) takes a Hann-windowed spectrum every 32 ms at 16 kHz. It requires a prominent peak, enough power around it and about 9 dB of separation from competing peaks outside a two-bin guard. [Quadratic interpolation](https://www.dsprelated.com/freebooks/sasp/quadratic_interpolation_spectral_peaks.html) in log power estimates frequency between bins. The thresholds below are engineering choices.

- A glide needs 8–20 successive frames, at least 93.75 Hz of travel and at least five directed steps of 5 Hz. A median of three smooths interior estimates. Large raw jumps and reversals veto a glide. A success latches until four frames of release. In combined mode a glide suppresses a melody from the same phrase.
- [Melodies](../../ambient/melody.py) use 4–18 blocks of 32 ms per standard note, or 3–24 blocks of 16 ms in quick mode. Two consecutive quiet blocks release a note. A local peak under another sound can bridge up to 64 ms of masking. Uncertain frames count toward duration but cannot establish pitch or minimum length. At least 60% of frames must be clear. Low-frequency attenuation is limited to following an existing note. Applying it to note starts admitted faint lead-ins and lost a public high–low–high example.
- Each note gets a median pitch from its stable center. In semitones, a difference at most 0.45 is Same, 1.25–12.5 is a step, and intermediate or larger differences invalidate the tune. Out-of-band notes, unstable notes and extra notes also invalidate it through the closing pause. There are 1,084 possible shapes of 2–6 steps after excluding sequences of all Same. Each supported action can have one assigned tune.
- The eight [six-note suggestions](../whistles.md#make-a-vocabulary) have a minimum edit distance of three on the step strings. The tests enumerate every variant within one insertion, deletion or substitution and check the sets are disjoint. One missing note makes a shorter tune. A changed pitch can alter both adjacent steps. This separation applies only within these eight mappings and assumes correct note boundaries. There is no automatic error correction.

## Release detection in 0.4.0a3

The [tone gate](../../ambient/whistle.py) tracks concentrated energy separately from the winning pitch. It compares the power in three neighboring bins with a decaying reference from recent clear tones. Once a note starts, the gate closes below 2% of reference power and needs 5% to reopen, roughly 14% and 22% in amplitude. After 64 ms without a tone the reference clears. This admits a new soft phrase without turning the tail of a louder whistle into repeated attacks.

A doubled or shifting tone can lose the clear pitch while retaining concentrated energy. Such an observation cannot supply a quiet gap or end a tune. A sustained ambiguous transition over 64 ms invalidates the attempt. The same decisions feed the two groups of three, pattern practice and live detection. The graph draws volume on each accepted pitch bar. A brief dropout or uncertain transition gets an amber dash.

In a repeat of the [melody replays](../../bench/README.md) with seed 90210, standard and quick timing each matched all 900 starter variations and 1,084 shapes. All 1,050 invalid phrases stayed quiet in each mode. In folds 3–5 of ESC-50, none of the 1,200 background clips matched an assigned melody. Six clips still caused eight glide events, from sirens and cats. Synthetic [release tests](../../tests/test_whistle_calibration.py) cover quiet tails, doubled tones and partially masked pauses. Real microphones and rooms can change the result.

## Earlier replays

The app uses the same detector as the bench. Each trial starts afresh. Counts describe **recognized patterns**, before the desktop checks a profile, gaze or consent. An unassigned shape can matter if you bind it later. A hit in a mixture requires exactly one intended event inside the scoring window.

### Generated and public gestures

| Input | Observation |
| --- | --- |
| Five generated kinds of glide, 250 each, seed 90210 | 1,250/1,250 detected, compared with 500 using the detector at `eff88ff`. The older detector missed fast, slow and delayed starts. |
| Six other generated shapes, 250 each | No triggers. The previous version accepted 239/250 two-step staircases. |
| Short tune variations, 150 per binding, seed 90210 | 900/900 matched and 1,050/1,050 generated invalid phrases stayed quiet in each timing mode. |
| Longer set, 200 per binding, seed 18400 | 1,600/1,600 matched in each timing mode with glides off. |
| Exhaustive clean shapes, seed 90210 | All 1,084 matched in each timing mode. This tests representability. |
| Eight [CC0 whistle previews](../../bench/README.md#whistle-trials) | Each public glide fired exactly once at all 64 block shifts. The separated high–low–high fired Down · Up at all shifts with quick notes only. Five other clips produced no event. Shifts reuse the same performance. |

The generators vary key, timing, alignment, drift, vibrato and noise within chosen envelopes. These high scores are useful regression checks. They cannot estimate accuracy on a new person.

### Other people whistling songs

[Queen Mary University of London’s MLEnd](https://mlenddatasets.github.io/hums_whistles/) provides performances of familiar songs. In the first sample each of 64 people supplied a hum and a whistle of the same song. The six-note set was designed after inspecting that sample. The second sample uses 56 different whistlers, seven per song. The [sampling procedure](../../bench/README.md#accidental-shortcuts-during-songs) is deterministic. The recordings contain no Ambient commands.

| Clips with at least one match | Paired hums / 64 | Paired whistles / 64 | Other whistlers / 56 |
| --- | ---: | ---: | ---: |
| Any glide, 1–4 kHz | 0 | 47 | 40 |
| Any detected shape, combined standard | 0 | 49 | 40 |
| Any detected shape, combined quick | 0 | 51 | 41 |
| Short set, melodies only, standard | 0 | 2 | 0 |
| Short set, melodies only, quick | 0 | 2 | 3 |
| Short set, melodies only, quick, 0.5–5 kHz | 0 | 4 | 4 |
| Six-note set, any tested setting | 0 | 0 | 0 |

People whistling music are a much stronger challenge than speech. Zero matches in one collection of songs does not imply immunity to unintended shortcuts. A short tune can still occur in a longer song after pauses. The availability of a microphone stop that never restarts listening is intentional.

### Environmental sound and speech

[ESC-50](https://github.com/karolpiczak/ESC-50/tree/33c8ce9eb2cf0b1c2f8bcf322eb349b6be34dbb6) contains selected five-second events. On the unmodified set, glides fired in 13/2,000 clips, down from 20 with the previous implementation. The 19 new events came from sirens, cats and a rooster. Neither short nor long suggested melodies fired. Widening quick notes to 500–5,000 Hz with glides off yielded one unassigned Same · Up from a crying baby.

[LibriSpeech test-clean](https://www.openslr.org/12/) supplied 2,620 recordings, 19,452.5 seconds of read English. No whistle event occurred with combined standard, combined quick or combined quick with the wider range. This excludes conversation, overlapping speech, playback echo and real device processing.

For mixtures, each background gets a seeded example. The ratio uses RMS over the full example and full background, including silences. The levels are digital mixing parameters. Standard and quick examples have different durations. We developed the masking checks on folds 1–2. Folds 3–5 supplied 1,200 new mixtures per level and timing, including 300 glides and 900 short tunes. We had already inspected background-only events across all folds.

| Level | Glide hits / 300 | Standard short hits / 900 | Quick short hits / 900 | Other assigned gesture / 1,200 in each timing |
| --- | ---: | ---: | ---: | ---: |
| +20 dB | 294 | 829 | 800 | 1 |
| +10 dB | 250 | 703 | 609 | 5 |
| 0 dB | 103 | 372 | 370 | 5 |

Every competing assignment came from a glide in a cat or siren clip. Some occurred alongside the intended gesture. During development, a sneeze had split a falling glide into Down · Down. Briefly following an obscured peak addressed that example. Requiring the original spectrum to start notes preserved the public human example at the cost of some synthetic hits.

The next comparison uses **all five folds**, this time cycling through the eight longer tunes with glides disabled. Treat these as descriptive results on familiar backgrounds. The samples are reused at three levels.

| Level | Standard hits / 2,000 | Quick hits / 2,000 | Other assigned tune in either timing |
| --- | ---: | ---: | ---: |
| +20 dB | 1,817 | 1,757 | 0 |
| +10 dB | 1,460 | 1,259 | 0 |
| 0 dB | 609 | 647 | 0 |

At 0 dB the standard run produced 1,173 misses and 218 unassigned shapes. The quick run produced 1,131 misses and 222 unassigned shapes. More bindings can turn some unassigned shapes into actionable errors. None of these experiments measures a desk false-action rate.

### Whistle to speech

[Replay the handoff](../../bench/README.md#speaking-after-a-whistle) with 11 commands, 11 other phrases, two synthetic voices and 16, 44.1 and 48 kHz input. With one read of simulated arm delay, starting speech 0 or 128 ms after the last note could leave just “close” or “pause” for the decoder. The worker now compares energy through the closing pause and pending arm, discards idle audio and acknowledges readiness before the UI says **Speak now**. It runs no speech detector before arming. Timing accounts for [unread device frames](https://python-sounddevice.readthedocs.io/en/latest/api/streams.html) and [resampler delay](https://python-soxr.readthedocs.io/en/latest/soxr.html).

All 264 early melody starts in that matrix requested a retry. With 512 ms of space at 48 kHz, Piper yielded 10/11 correct commands and eSpeak 6/11. Both parsed “type of material” as dictation. Typing is locked by default and always requires an explicit review. This energy check can also reject a noisy room or miss faint speech. Use the prompt and inspect the proposal.

### At the desk

Try one personally chosen sound, one short preset and one six-note preset. Repeat each five times, then after a break without the chart. Include ordinary conversation, music and spontaneous whistling. Count intended attempts, unheard attempts, wrong bindings, retries, time to the first usable response and effort separately. Use Preview and dummy targets. Stop if the person wants a break. No audio recording is needed.

## Single-breath bends

An Arch sweeps up and back. A Dip sweeps down and back. The [new recognizer](../../ambient/bends.py) waits for the return and 128 ms of release instead of deciding during the first leg. This is an opt-in alternative to glides. It reuses the pitch spectra at 16 ms intervals and can work alongside separate-note melodies. A partial melody suppresses a bend starting inside it.

Engineering choices for this trial include 14–48 tonal observations, one possible missing observation, a turn in the middle half of the phrase and two sweeps of 3–10 semitones each. The first and last three observations must have median smoothed pitches within 2.5 semitones. Both legs must be smooth enough to reject steps, multiple turns and trills. No absolute key is required.

On the first 800 generated mixtures per level (ESC-50 folds 1–2, seed 18423), the initial detector got 499 at +10 dB and 189 at equal RMS. Allowing the same limited rumble attenuation used for notes while **following** a bend raised those counts to 560 and 278. Half the observed frames still need a clear peak without that aid. Relaxing peak dominance in an exploratory replay also admitted interfering sounds near the edges of a whistle and reduced hits at +10 dB. We kept the original peak thresholds.

Results from [the replay commands](../../bench/README.md#whistle-bends), 23 December 2026. Counts below refer to bends alone, with melodies unassigned.

| Input | Result |
| --- | --- |
| 500 generated sweeps, seed 18424 | 492 hits, 8 misses. Median delay from the end of the signal to the triggering block was 133 ms, p95 148 ms. Device and GUI queues add delay. |
| 500 each of shallow, short, long, stepped, double-turn, incomplete, one-way and separated sweeps | 0 bend events in 4,000 trials. |
| Eight public examples, 64 alignments each | The reversal (498167) registered as Dip at 60 alignments. The other clips, including the joined low–high–low with a second turn, yielded no bends. These clips informed development. |
| 64 MLEnd hums, 64 paired whistles and 56 additional whistles | 0 clips with bends. The original glides often matched these songs. This collection has been inspected before. |
| ESC-50 folds 3–5, unmodified | 0 bend events in 1,200 five-second clips. |
| Separate mixtures, seed 18424, same folds, +10 dB | 863/1,200 correct with standard timing and 817 with quick notes. The remainder were misses. |
| Same mixtures at equal RMS | 416 correct, 782 misses and 2 outside the timing window with standard timing. Quick notes yielded 388 correct, 810 misses and 2 timing errors. Neither level produced the opposite bend or multiple bends. |
| LibriSpeech test-clean, standard timing | 0 bends in 2,620 read-speech recordings. |

In the generated Arch-to-speech handoff with Piper, one block of GUI delay and 192–384 ms gaps, 10 of 11 commands parsed correctly and 10 of 11 negatives were ignored at each tested device rate. “Scroll up” could decode as “Grow up”. “Type of material” matches the typing grammar. It requires permission and explicit confirmation. Speaking through the release usually caused a retry or missed activation. Wait for **Speak now**. None of these replays tested a physical microphone, a live user, downstream speech actions or resistance to audio playback in the room.
