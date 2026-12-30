import QtQuick
import QtQuick.Layouts
import "Style.js" as S

PageScroll {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property bool on: shell.camera
    readonly property bool results: prefs.accuracy.length > 0
    readonly property int screens: prefs.screens.length
    readonly property bool downloading: prefs.download === "gaze"
    readonly property bool checked: prefs.accuracy.some(a => a.grade !== "Preview")
    readonly property bool comparing: prefs.review && prefs.calibrated
    readonly property bool recheck: prefs.reviewMode === "check"
    readonly property bool hasPairs: prefs.accuracy.some(a => a.pairs > 0 || a.saved.pairs > 0)
    readonly property int pairSpacing: results ? prefs.accuracy[0].spacing : 0
    property bool forgetting: false
    readonly property bool practicing: !!desk.guideState.practice
    onPracticingChanged: {
        if (!practicing && visible)
            Qt.callLater(() => { contentY = Math.max(0, Math.min(practice.y, contentHeight - height)) })
    }
    onVisibleChanged: { contentY = 0; forgetting = false }
    onResultsChanged: contentY = 0
    function showStep() {
        const bottom = Math.max(0, contentHeight - height)
        // Saved checks sit above practice and alignment. The calibration
        // and review actions are at the bottom of their respective views.
        contentY = root.shell.tourTarget === "checkMap" ?
            Math.min(bottom, Math.max(0, scores.y + scores.height - height)) : bottom
    }
    function scoreCells(name, check) {
        const cells = [name, check.hits + "/" + check.total, check.median + " px", check.p90 + " px"]
        if (hasPairs) cells.push(check.pairs ? check.shifts + "/" + check.pairs : "—",
                                check.pairs ? check.landed + "/" + check.pairs : "—")
        return cells.concat(check.grade)
    }
    function duration() {
        const spoken = root.prefs.feedback.calibration_audio && root.shell.audio.player && root.shell.audio.espeak
        const seconds = (spoken ? 45 : 35) + 30 * Math.max(0, screens - 1)
        const min = Math.floor(seconds / 60)
        const sec = seconds % 60
        return (min ? min + " min " : "") + (sec ? sec + " sec" : "")
    }

    Section {
        id: scores
        visible: root.results
        heading: root.comparing ? "Compare with your saved calibration" : root.prefs.review ? "Check your accuracy" : "Saved gaze accuracy"
        description: root.comparing ?
            "New results appear above the saved ones." : ""
        gap: root.comparing ? 10 : 15
        edge: root.prefs.review ? "#49655b" : S.divider
        AccuracyReview {
            visible: root.prefs.review
            results: root.prefs.review ? root.prefs.accuracy : []
        }
        ScoreRow {
            header: true
            hints: ({
                "Hits": "Estimates that landed on the intended display.",
                "Median": "Typical distance from the target. Lower is better.",
                "90th pct.": "Estimated distance covering nine out of ten attempts.",
                "Shifts": "How often gaze followed the " + root.pairSpacing + " px shift between dots.",
                "Both dots": "Pairs where both estimates landed within " + root.pairSpacing / 2 + " px of their targets.",
                "Grade": "Which actions are available on this display."
            })
            cells: root.hasPairs ? ["Display", "Hits", "Median", "90th pct.", "Shifts", "Both dots", "Grade"] :
                                   ["Display", "Hits", "Median", "90th pct.", "Grade"]
        }
        Repeater {
            model: root.prefs.accuracy
            ColumnLayout {
                id: result
                required property var modelData
                Layout.fillWidth: true; spacing: 9
                Rectangle { Layout.fillWidth: true; color: S.divider; height: 1 }
                ScoreRow {
                    objectName: "gazeScores"
                    cells: root.scoreCells(result.modelData.name, result.modelData)
                    warning: result.modelData.grade === "Preview"
                }
                ScoreRow {
                    saved: true
                    visible: root.comparing
                    cells: root.comparing ? root.scoreCells("Saved", result.modelData.saved) : []
                }
            }
        }
        Copy {
            visible: !root.prefs.review && !root.checked
            Layout.fillWidth: true; wrapMode: Text.Wrap
            text: "Calibrate again in even light. Keep both eyes visible."
            size: 13; color: S.amber
        }
        RowLayout {
            visible: root.prefs.review
            Layout.fillWidth: true
            ActionButton {
                objectName: "discardMap"; guided: root.shell.tourTarget === objectName
                text: root.prefs.calibrated ? "Keep previous" : "Discard"
                quiet: true
                onClicked: desk.action("discard")
            }
            Item { Layout.fillWidth: true }
            ActionButton {
                objectName: "retryMap"; guided: root.shell.tourTarget === objectName; glyph: "refresh"
                text: root.recheck ? "Repeat check" : "Try again"
                onClicked: {
                    if (root.recheck) desk.action("check")
                    else if (root.prefs.reviewMode === "recenter" && root.checked) desk.action("recenter")
                    else desk.action("calibrate")
                }
            }
            ActionButton {
                objectName: "saveMap"; guided: root.shell.tourTarget === objectName
                text: root.recheck ? "Save checks" : "Save calibration"
                primary: true; glyph: "check"
                onClicked: desk.action("accept")
            }
        }
        RowLayout {
            visible: !root.prefs.review
            Layout.fillWidth: true
            ActionButton {
                visible: !root.forgetting
                text: "Remove map"; small: true; quiet: true
                onClicked: root.forgetting = true
            }
            ActionButton {
                visible: root.forgetting
                small: true; danger: true; text: "Delete this calibration"
                onClicked: { root.forgetting = false; desk.action("forget") }
            }
            ActionButton { visible: root.forgetting; quiet: true; small: true; text: "Keep"; onClicked: root.forgetting = false }
            Item { Layout.fillWidth: true }
            ActionButton {
                enabled: root.on
                objectName: "checkMap"; guided: root.shell.tourTarget === objectName; text: "Check again"; glyph: "Calibration"
                help: root.hasPairs ? "Repeat five checks including four close pairs per display." : "Measure the current map on five fresh targets per display."
                onClicked: desk.action("check")
            }
            ActionButton {
                enabled: root.on
                objectName: "recenter"; text: "Recenter"; glyph: "target"
                help: root.hasPairs ? "Look at each center and follow the light through the checks." : "Look at each center, then check five fresh targets."
                onClicked: desk.action("recenter")
            }
        }
    }
    PracticePanel {
        id: practice
        shell: root.shell
        visible: root.results && !root.prefs.review
    }
    Section {
        visible: !root.prefs.review
        gap: 14
        RowLayout {
            Layout.fillWidth: true; spacing: 24
            CameraPreview {
                shell: root.shell
                Layout.fillWidth: true
                Layout.preferredWidth: 370
                Layout.preferredHeight: Math.max(165, Math.min(240, width * 0.60, root.height - 395))
            }
            ColumnLayout {
                Layout.fillWidth: true; Layout.preferredWidth: 355; spacing: 12
                Copy { Layout.fillWidth: true; size: 18; strong: true; text: "Camera alignment" }
                Copy {
                    Layout.fillWidth: true; color: S.sub; wrapMode: Text.Wrap; lineHeight: 1.25
                    text: root.on ? "Sit where you normally work. Keep both eyes visible and the camera steady." :
                          root.shell.cameraStep.action === "camera" ? "Position your camera near eye level and use even light on your face." :
                          root.shell.cameraStep.detail
                }
                Copy {
                    Layout.fillWidth: true; size: 13; wrapMode: Text.Wrap
                    visible: root.on
                    color: S.accent
                    text: root.downloading ? root.prefs.progress : root.prefs.mirror ? root.shell.live.alignment : root.prefs.resolution + "   ·   " + root.shell.live.fps + " fps"
                }
                RowLayout {
                    ActionButton {
                        visible: root.on || (!root.shell.busy && root.shell.cameraStep.action !== "camera")
                        objectName: "align"; guided: root.shell.tourTarget === objectName
                        text: root.on ? root.prefs.mirror ? "Hide mirror" : "Show mirror" : root.shell.cameraStep.button
                        glyph: root.on ? "eye" : root.shell.cameraStep.glyph
                        enabled: root.shell.canTakeStep
                        primary: !root.on && !root.downloading && !root.shell.busy
                        small: root.on
                        onClicked: {
                            if (root.on) desk.action("mirror")
                            else root.shell.cameraAction(true)
                        }
                    }
                    ActionButton {
                        objectName: "gazeDepth"
                        visible: root.prefs.mirror && root.shell.live.frame > 0 && root.shell.canInspect
                        small: true; glyph: "scene"
                        text: root.prefs.download === "depth" ? "Cancel" : "3D scene"
                        help: "Inspect the full camera scene, including outside the gaze crop"
                        onClicked: root.shell.inspectDepth("gaze")
                    }
                }
            }
        }
        OptionRow {
            title: "Camera framing"
            detail: "Choose Close for a distant face or Wide for more room to move."
            Picker {
                objectName: "framing"
                Accessible.name: "Camera framing"
                enabled: !root.shell.busy
                model: ["Wide", "Center", "Close"]
                currentIndex: root.prefs.framings.indexOf(root.prefs.options.framing)
                onActivated: i => {
                    if (root.prefs.options.framing !== root.prefs.framings[i])
                        desk.edit("desktop.framing", root.prefs.framings[i])
                }
            }
        }
    }
    Section {
        visible: !root.prefs.review
        heading: (root.results ? "New calibration" : "Follow the light") + "   ·   About " + root.duration()
        description: "When the light stops, watch until the ring closes. Keep looking at the center during head movements. For pairs, look at the filled dot." +
            (root.shell.micOn ? " Starting calibration turns off the mic." : "")
        gap: 12
        OptionRow {
            title: "Calibration audio"
            detail: !root.prefs.feedback.calibration_audio ? "Muted. On-screen guidance stays visible." :
                !root.shell.audio.player ? "Install paplay or aplay for audio feedback." :
                !root.shell.audio.espeak ? "Taps only. Install eSpeak NG for instructions." :
                root.shell.audio.guideProblem || "Spoken instructions and a tap for each hold. Press M during calibration to mute."
            GuideAudio { audible: root.prefs.feedback.calibration_audio }
        }
        ReticleKey {}
        Copy {
            Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13; color: S.sub
            text: "If the ring stays amber, press Enter to use your current pose or Space to skip head movements."
        }
        RowLayout {
            Layout.fillWidth: true
            Copy {
                Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13; color: S.dim
                text: "P pauses. Backspace repeats a target. Esc exits."
            }
            ActionButton {
                objectName: "beginCalibration"; guided: root.shell.tourTarget === objectName
                primary: true; enabled: root.on && root.prefs.layoutOK
                text: "Begin calibration"; glyph: "Calibration"
                onClicked: desk.action("calibrate")
            }
        }
    }

}
