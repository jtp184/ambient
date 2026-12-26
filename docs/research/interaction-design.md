# What does a glance mean in Ambient?

**Looking aims. A deliberate command asks. Only Control can act.** A person should be able to predict those consequences from the interface, including when the main window is behind another app.

This is a design inspection and a plan for observation. We have no user study or physical webcam results for this version. A successful simulated trial can check the arithmetic and wording. It cannot tell us how tiring the interaction feels.

## Reading the interface

[Peirce’s account of signs](https://plato.stanford.edu/entries/peirce-semiotics/) offers three useful ways a person might read a cue. An icon resembles what it represents, an index points to something through a real connection, and a symbol relies on a learned convention. One cue can work in several ways.

- The **display map** resembles the desk. Match orientation, position and gaps. A sketch of a monitor should never imply that the app is streaming its contents.
- A **moving ring** indicates the current estimate. A stationary outline can indicate the intended recipient of an action. They must remain distinguishable when the eyes move to read a prompt. A stable gaze does not guarantee that a small button is inside the estimated area.
- **G**, a whistle and a thumbs-up have learned meanings. Show the verb next to the key when it matters. Teach gestures only when available. A held thumb needs a visible acknowledgement and an easy way to abandon it.

[De Souza’s semiotic engineering](https://mitpress.mit.edu/9780262527095/the-semiotic-engineering-of-human-computer-interaction/) treats interaction as communication between designers and users. The [semiotic inspection method](https://bib-di.inf.puc-rio.br/ftp/pub/docs/techreports/09_31_salgado.pdf) suggests inspecting the controls at rest, the changes during use and the explanations separately, then looking for contradictions. [Norman on signifiers](https://jnd.org/signifiers-not-affordances/) adds a practical test. Can someone discover what is possible here, how to do it and what happened?

## Inspection of the December 22 desktop

These are hypotheses from the implementation at `4a9d2cb`. Test them with people before treating them as findings about behaviour.

| Moment | Possible misreading or effort | Design response to test |
| --- | --- | --- |
| Camera on, mic on | A lit mic could mean audio level monitoring, arming or active transcription. | Separate device state, invitation to speak and speech in progress. Always offer a way out. |
| Looking at a target | A ring that changes only hue can look like an automatic dwell click or a successful selection. | Alpha 2 uses a thin amber ring while waiting and a heavier mint ring when settled. State that a command is still required. Keep the center clear of small targets. |
| Trying a workspace action | Looking back at the Point button to click it changes the target. Three simultaneous keys may be hard to hold. | Teach aiming in Preview with single keys on a dedicated surface. Keep global shortcuts configurable and show the actual binding. Never turn elapsed dwell into consent. |
| Reviewing a proposal | Reading the prompt competes with holding the original gaze. The word “Confirm” alone does not explain a cancellation. | Keep the proposed target visible. Say where to look back, how to confirm and how to cancel. Preserve the check on the original window. |
| Hearing or seeing a result | “Move pointer” can be a suggestion, a request or a claim of success. | Give Preview, pending, submitted and withheld actions distinct wording. Avoid promising an outcome beyond what the OS acknowledged. |
| Leaving a full-screen view | “Stop” could leave capture running. | Distinguish leaving the activity from stopping both sensors. Check that the previous keyboard focus returns. |
| Coming back after a break | A saved grade may look like a current measurement. | Compare fresh checks with the saved numbers before a correction. Keep the previous map until the user chooses to replace it. |

[Jacob’s work on inadvertent activation](https://www.cs.tufts.edu/~jacob/papers/hartson.pdf) is a reason to keep gaze and commitment separate. [Amershi and colleagues](https://www.microsoft.com/en-us/research/publication/guidelines-for-human-ai-interaction/) offer a wider framework for communicating capability, handling error and giving the user control. Neither establishes a safe dwell time for this desk.

## A small pointing comparison

Use the same positions and sizes in each method. Vary which method comes first across targets. Include plausible neighboring controls and empty gaps. Keep a separate outcome for hitting a neighbor, missing into empty space, choosing a different display, withholding a command and skipping a target. Report counts with the full denominator. Include elapsed time as well as error distance for actual placements. A fast method that misses often and a method that waits through most attempts need different attention.

[Skovsgaard and colleagues’ comparison of gaze selection techniques](https://doi.org/10.1080/0144929X.2011.563801) motivates measuring time alongside hits. Two useful reference widths are [24](https://www.w3.org/WAI/WCAG22/Understanding/target-size-minimum.html) and [44](https://www.w3.org/WAI/WCAG22/Understanding/target-size-enhanced.html). Use Qt logical pixels locally. Those web guidelines refer to CSS pixels and have exceptions. This is a practical comparison, with no claim of web conformance or equivalent visual angle. Also inspect [non-colour cues](https://www.w3.org/WAI/WCAG22/Understanding/use-of-color.html) and [visible keyboard focus](https://www.w3.org/WAI/WCAG22/Understanding/focus-visible.html).

A target-selection error includes the person’s response to feedback, smoothing, key timing and possibly magnification. Keep that measure separate from calibration errors on held fixations. Following the [eye-tracking reporting guideline](https://link.springer.com/article/10.3758/s13428-023-02187-1), note display size, viewing distance, lighting, head movement, calibration method, effective frame rate and data loss when interpreting results. A rejected command is an interaction outcome. It is a different quantity from lost camera frames.

## Observe before tuning

[ISO 9241-210](https://www.iso.org/standard/9241-210) places human-centred design throughout development. For each iteration, observe a person doing a real task in their normal posture, revise the most consequential misunderstanding, and repeat with a fresh participant. Include people who use different keyboard layouts, glasses, one-handed input or switches. Obtain permission for observation. Use dummy windows and nothing sensitive. No recording is necessary.

1. **First encounter.** Without explaining the icons, ask the person to identify which sensors are on and whether looking alone could move anything. Ask what they expect to happen before they try a command.
2. **Reach a small control.** In Preview, compare direct aiming and the lens on a laptop and on each display of the three-screen desk. Let the person rest or stop. Note the first unaided success, glances back at instructions, repeated chords, head turns, misses, wrong targets and withheld actions. Ask about effort after a block so speaking does not change the task.
3. **Recover.** Ask the person to leave the lens, cancel a proposed action, and then stop capture. Separately test loss of tracking, an unavailable shortcut and a window that changes while a request is pending. Record the expected and actual effects and whether help was needed.
4. **Return.** After a normal break, check the saved map before recentering, repeat the same pointing tasks and compare by display. Ask what the person remembers without prompting. Record fatigue and any changes to lighting, position, input method or framing.
5. **Decide.** Treat an unexpected action or misunderstood sensor state as a reason to pause that path. Investigate a repeated directional error before changing the fit. If a person can aim but cannot use the chord, work on input effort. If they misread a cue, revise the cue and its explanation together. Keep disagreements and negative observations in the report.

A few attempts are useful feedback for one person. They cannot establish population accuracy, a reliable tail latency or an unattended false-action rate.
