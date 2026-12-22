# Personalizing Ambient

Run `ambient config init` once to create a commented personal file. It
refuses to overwrite an existing file. Use `ambient config path` to find
the file being read and `ambient config check` to validate every profile.
All commands here are local. Replay only produces previews.

## Try a change before saving

The starter includes a shared base, a quiet profile with hotkey arming,
and a bench profile that requests confirmation for moves.

```bash
ambient config list
ambient config diff --profile bench --set gaze.samples=2
ambient replay --profile bench --set gaze.samples=2 < example.jsonl
ambient config save --profile bench --set gaze.samples=2
ambient config show --profile bench
ambient config save --profile bench --unset gaze.samples
```

The bench example ends with a proposed move. A confirmation requires
fresh gaze on the original monitor. To try the original example without
your personal settings use `ambient replay --config example.toml < example.jsonl`.

- `defaults` prints the built-in preferences, allowed values and ranges.
- `show` prints the resolved TOML for one session, including the layout.
- `diff` compares that session with the base before overrides.
- `save` edits the **base** unless you name a profile. It validates the
  entire batch before replacing the file. Comments on untouched settings
  survive. Use `--unset` to remove an explicit value and resume inheritance.
  Create new profiles in the file, then edit them by name from the CLI.

Values use TOML syntax. Keep the inner double quotes on strings and use
shell single quotes around the assignment. To change your default, run
`ambient config save --set 'default_profile="quiet"'`. To restore the
base, run `ambient config save --unset default_profile`.

## How files and profiles work

Ambient checks the following paths in order. Explicit paths must exist
for reads.

1. The file named by `--config`.
2. The path in `AMBIENT_CONFIG`.
3. `$XDG_CONFIG_HOME/ambient/config.toml`, normally `~/.config/ambient/config.toml`.
4. The current directory's `example.toml` for reads only.

For a private file inside the checkout, set
`export AMBIENT_CONFIG="$PWD/.lab/preferences.toml"` before initializing.
A save never implicitly writes the repository example. To keep a separate
calibration proposal, redirect `ambient calibrate` to a **different** file.

The base supplies the physical layout and shared preferences. A named
profile changes only the keys it specifies. Lists replace the whole
inherited list. The final layer consists of repeatable `--set` arguments.
Use `--profile base` to bypass a named default. Output mappings and
calibrated angles are shared across profiles. Use separate files for
different machines.

Append a profile like this to the starter file.

```toml
[profiles.reading]
level = 3
require_window = true

[profiles.reading.controls]
triggers = ["hotkey", "whistle"]
disabled_actions = ["close", "type"]
confirm_actions = ["move"]
open_listening = false

[profiles.reading.timing]
quiet_ms = 4000

[profiles.reading.feedback]
voice = "silent"
target = "os"
```

To switch during a replay, insert the JSON line emitted by
`ambient-emit 500 profile reading` in timestamp order. Profile changes
reset gaze, pending approvals, speech, temporary target and voice choices.
Refresh window observations before the next command. CLI overrides,
playback protection and speech numbering survive. A context QR changes
the context and attention level within the profile. It cannot select
a different profile.

## Speak familiar names

Add these tables at the top level. For profile-specific names use, for
example, `[profiles.reading.vocabulary.phrases]`.

```toml
[vocabulary.outputs]
"big screen" = "center"

[vocabulary.workspaces]
research = 3

[vocabulary.phrases]
"take five" = "pause"
"send it over" = "move this to the left"
```

Try “focus the big screen”, “workspace research” or “take five”.
You can also run `ambient config save --set 'vocabulary.phrases."take five"="pause"'`.
Recognition ignores capitalization, repeated spaces and sentence endings.
Phrase targets must be built-in commands. Aliases cannot shadow commands,
chain to other aliases, create dictation payloads or bypass confirmation.
Agent dictation and the contents of a “type” command retain their wording.

## Tuning guide

|Setting|Effect|
|---|---|
|`level`|0 and 1 suppress previews. 2 enables gaze and armed actions. 3 adds gesture, QR and attention signals. 4 permits open listening if enabled.|
|`require_window`|Require a container observation for move, close, scroll and type.|
|`gaze.samples`, `gap_ms`|Consecutive samples required for a monitor choice and maximum spacing between them.|
|`gaze.radius_deg`, `margin_deg`|Maximum distance from the nearest center and minimum advantage over the runner-up.|
|`gaze.stale_ms`|How long the last reliable gaze remains usable.|
|`timing.arm_ms`, `speech_ms`|Maximum wait for speech onset and then a final transcript.|
|`timing.confirm_ms`, `approval_ms`|Separate deadlines for action confirmation and agent approval.|
|`timing.quiet_ms`|Suppress ordinary notices after input at levels 3–4. Zero disables suppression.|
|`controls.triggers`|Allowed arming events. An empty list disables all three.|
|`controls.open_listening`|Allow unarmed speech at level 4. Voice approval always needs arming.|
|`controls.gestures`, `codes`|Enable thumb decisions and QR handling. Open palm remains available for cancellation.|
|`controls.disabled_actions`, `confirm_actions`|Block OS actions or require extra confirmations. Typing and closing always require confirmation when enabled.|
|`feedback.voice`, `target`|Initial voice and destination after a reset. Verbal mode previews speech without playback.|

For asynchronous transcripts, emit matching numbered events such as
`ambient-emit 100 onset --utterance 7` and
`ambient-emit 750 final pause --utterance 7`. Once numbering starts, use
increasing onset numbers for the rest of the session. A late final with
a different number cannot consume the current utterance.

## Raw observation replay

Use `contour` with value `rise` or `fall` for classified whistle observations.
In `[controls]`, set `rising` and `falling` to `"arm"`, `"cancel"` or
`"ignore"`. Defaults are arm and cancel respectively. Removing whistle
from `triggers` disables both. A plain `whistle` event is already an
activation, so it bypasses contour classification.

The `hand` event takes one classifier label per timestamp. After an
approval request, supply two consecutive `None` labels, then three
`Thumb_Up` or three `Thumb_Down` labels to preview a decision. Unknown
observations use `Unknown`. `Open_Palm` cancels immediately. Configure
`controls.release_samples`, `controls.hand_samples` and
`controls.hand_gap_ms` (default 200 ms). A long gap requires a new
release. The older `gesture` event represents an already filtered edge.
These previews cannot grant permissions.

## Confirmation by trigger

New starter files include a `cautious` profile. To add it to an existing
file, append the following table.

```toml
[profiles.cautious.controls]
confirm_sources = ["wake", "open"]
approval_triggers = ["hotkey"]
gestures = false
```

`confirm_sources` adds a confirmation step for OS speech commands that
started via hotkey, wake, whistle or unarmed level-4 listening (`open`).
It combines with `confirm_actions`. Explicit focus events are separate.
`approval_triggers` limits which enabled triggers can arm a spoken agent
decision. Gesture decisions are controlled separately. The base defaults
preserve the previous behavior. These settings only affect previews.

Try `ambient config diff --profile cautious` to review the differences.
