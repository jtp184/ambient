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
