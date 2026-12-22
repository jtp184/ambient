# Live validation runbook

Start with the desktop, then repeat on the laptop. Today you can check
the router, collect consented samples and measure real whistles. Full
glance-and-speak validation still needs timestamped camera and microphone
capture connected to the workers. The CLI previews actions only.
Use the [coverage table](offline.md) to track missing integrations and
the [roadmap](roadmap.md) to decide when a milestone closes.

## 1. Establish a baseline

Follow the [environment setup](../README.md#try-the-replay) on each host.
From the repository root in Bash, run

```bash
source .lab/env/bin/activate
git rev-parse HEAD
ambient doctor
ambient evaluate --strict --config example.toml example-scored.jsonl example-confirmation.jsonl
ambient calibrate --config example.toml < example-calibration.jsonl
```

Expect one correct preview in the first file and two in the second, with
zero misses, errors or unlabeled events. Calibration should print centers
of -25, 0 and 25 degrees. Resolve discrepancies before collecting data.
These are fictional inputs. Doctor only lists hints. On Linux, use
`arecord -l` and `v4l2-ctl --list-devices` (alsa-utils and v4l-utils)
to identify the mic and camera. Check framing and lighting in a local
camera preview, then close it to release the device.

## 2. Prepare two sessions

Get explicit consent from everyone in range before debug capture. Keep
a visible recording indicator on throughout. Stop if anyone withdraws
consent or enters unexpectedly. Keep private material out of frame and
use dummy commands. Agree on deletion time before recording. Store raw
media, transcripts and previews locally under the ignored `.lab/` directory.
Delete them at the agreed time and commit only anonymous aggregates.

Use one session to tune and calibrate. Freeze settings and model versions,
then start a fresh held-out session after leaving and returning to the desk.
If you change settings after reviewing results, collect another held-out
session. The counts below are suggested starting points. Set limits for
misses, false triggers/hour, p95 latency and CPU by level before testing.
Leave a criterion open if it has no agreed limit.

For each session record the commit, host, power mode, device IDs, camera
resolution and frame rate, mic gain, room noise, lighting, seating distance,
monitor layout, profile and model versions. Create a fresh private directory
in the same shell for each run.

```bash
umask 077
RUN=$(mktemp -d .lab/session-XXXXXXXX)
echo "$RUN"
```

Keep a trial sheet with one row per attempt, including failures. Use times
relative to the recording start. Label intent independently of detector
output. For multiple streams use a shared monotonic clock or a visible and
audible sync cue and check drift at the end.

```csv
trial,start_ms,end_ms,target_at_onset,expected_action,expected_destination,observed_action,observed_target,preview_ms,notes
```

## 3. Test a real microphone now

With the indicator active, record 30 seconds. Whistle three rising sweeps
then three falling sweeps, each about half a second long with quiet gaps.
Note their times. If the default mic is wrong, add `-D plughw:CARD,DEV`
using the card and device numbers from `arecord -l`.

```bash
arecord -t wav -f S16_LE -r 16000 -c 1 -d 30 "$RUN/whistles.wav"
```

Run the same contour detector used by the integrated demo.

```bash
python - "$RUN/whistles.wav" <<'PY'
import sys, wave
import numpy as np
from ambient.whistle import Contours

with wave.open(sys.argv[1], "rb") as audio:
    assert audio.getparams()[:3] == (1, 2, 16000)
    detector = Contours()
    frames = 0
    while len(data := audio.readframes(512)) == 1024:
        frames += 1
        contour = detector.push(np.frombuffer(data, dtype="<i2") / 32768.0)
        if contour:
            print(frames * 32, "ms", contour)
    print(frames * 0.032, "seconds analyzed")
PY
```

Match each detection to one labeled sweep by time and direction. Count
misses, reversals and extra hits separately. Timestamps mark frame ends.
If silent, verify the recorded signal and mic selection before tuning.
Repeat with a new filename in both commands for a negative run. Set
`-d 3600` for an hour of ordinary typing, conversation and music without
intentional triggers. Divide extra detections by analyzed negative hours.
Report exposure even for zero hits. This measures contours only. Count
wake detections, router arms and unwanted previews separately once wired.

## 4. Collect and score desk trials

A local recorder can collect these trials now. Scoring sensor performance
requires a worker or adapter that consumes the recordings and exports
timestamped observations. Keep actuation disabled.

|Trial|Procedure|What to record|
|---|---|---|
|Monitor selection|During tuning, look at each monitor center and collect at least five measured yaw samples per output. During evaluation, visit each output ten times in shuffled order, holding for two seconds. Repeat in dim light and after shifting posture.|Intended versus selected monitor, no selection, time to stable switch and spurious switches while holding.|
|Speech|Try the same 50 labeled actions across candidate models. Include wake phrase and rising whistle, speaking immediately and after a half-second pause. Include unrelated speech and interrupted commands.|Missed arms, clipped first words, transcript errors, intent accuracy and end-of-speech to preview p50/p95 including endpoint delay.|
|Glance and speak|Look at center, whistle, say “move this to the left” and look right after speech begins. Repeat without arming at level 2.|Expect one move from center to left when armed and silence when unarmed. Count wrong sources separately from misses.|
|Confirmation|Use dummy close and type requests. Try fresh confirmation, cancellation, a delay over three seconds, changed gaze and repeated confirmation.|Only a valid fresh confirmation may release an action, once. Stop before enabling actuation on any unintended release.|

For calibration, copy the structure of [the sample](../example-calibration.jsonl)
into `$RUN/yaw.jsonl`. Use output names from your config and yaw in degrees
from the pose worker. Review the candidate centers and physical output
mapping before using them. Keep the full reviewed config as `$RUN/test.toml`.

```bash
ambient calibrate --config example.toml < "$RUN/yaw.jsonl" > "$RUN/candidate.toml"
```

For router checks, format observed events like [the scored fixture](../example-scored.jsonl)
and [confirmation fixture](../example-confirmation.jsonl). Order by elapsed
milliseconds, preserve utterance IDs and label every event with the expected
preview or `"expect":null` for silence. Use one file per independent session.
Keep missing sensor events in the trial sheet since replay cannot score an
event absent from the file. Hand-entered transcripts test routing only.

```bash
ambient evaluate --strict --config "$RUN/test.toml" "$RUN/events.jsonl"
```

## 5. Verify live integrations as they become available

- **M1–M2** — With live capture, repeat section 4 in preview mode. Then
  use a disposable i3 workspace with identifiable dummy windows and a
  manual disable control. Check hotkey focus on every output, then one
  armed move. Verify actual window identity and destination. Disable
  immediately on an unsolicited action or wrong target.
- **M3** — With speaker output and a test agent, play replies near the
  mic, interrupt playback and disconnect during approval. Check for
  self-triggering, stale decisions and duplicate delivery on reconnect.
- **M4** — At desk and bench distances, hold, remove and repeat gestures
  and QR codes against clear and cluttered backgrounds. Count misses,
  duplicate events and false matches. Repeat both whistle directions.
- **M5–M6** — Compare notification suppression during typing and rest.
  Measure region error before and after gradual drift and abrupt movement
  with adaptation disabled. Test pointing and grasping with adjacent
  objects and empty hands. Record wrong selections and abstentions.
- **Both hosts** — Run each level 0–4 for a suggested 15 minutes under
  comparable activity. Separate startup from steady state. Sample the
  entire worker tree, reporting CPU (100% per core), RSS, delivered fps,
  dropped frames, temperatures and latency early and late. Check levels
  0–1 produce no previews. Repeat longer if temperatures are still rising.

## 6. Record the decision

Add a row per host, level and condition to [benchmark results](research/benchmarks.md).
Separate replay, recorded sensor input, live previews and actual effects.
Include the agreed limits and link failures to anonymous trial IDs.

|Commit / host / level|Mode and condition|Trials / negative hours|Correct / missed / wrong / extra|False triggers/h|p50 / p95 ms|CPU / RSS / fps / temperature|Limits and verdict|
|---|---|---|---|---|---|---|---|
| | | | | | | | |

Mark passed only when the stated limits and corresponding roadmap exit
are met. Mark failed for measured violations and blocked for missing
adapters or evidence. Keep untested conditions visible.
