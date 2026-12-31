import QtQuick
import QtQuick.Layouts
import "Style.js" as S

PageScroll {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property bool on: shell.camera
    readonly property bool results: prefs.accuracy.length > 0
    readonly property bool saved: results && !prefs.review
    readonly property bool canCalibrate: on && prefs.layoutOK
    readonly property bool downloading: prefs.download === "gaze"
    readonly property bool checked: prefs.accuracy.some(a => a.grade !== "Preview")
    readonly property bool comparing: prefs.review && prefs.calibrated
    readonly property bool recheck: prefs.reviewMode === "check"
    readonly property bool hasPairs: prefs.accuracy.some(a => a.pairs > 0 || a.saved.pairs > 0)
    readonly property int pairSpacing: results ? prefs.accuracy[0].spacing : 0
    readonly property string savedMap: prefs.savedMap
    property bool forgetting: false
    readonly property bool practicing: !!desk.guideState.practice
    onPracticingChanged: {
        if (!practicing && visible)
            Qt.callLater(() => { contentY = Math.max(0, Math.min(practice.y, contentHeight - height)) })
    }
    onVisibleChanged: { contentY = 0; forgetting = false }
    onSavedChanged: { contentY = 0; forgetting = false }
    onSavedMapChanged: forgetting = false
    onResultsChanged: contentY = 0
    onOnChanged: forgetting = false
    onPrefsChanged: if (forgetting && (prefs.review || shell.busy)) forgetting = false
    function scoreCells(name, check) {
        const cells = [name, check.hits + "/" + check.total, check.median + " px", check.p90 + " px"]
        if (hasPairs) cells.push(check.pairs ? check.shifts + "/" + check.pairs : "—",
                                check.pairs ? check.landed + "/" + check.pairs : "—")
        return cells.concat(check.grade)
    }

    Component {
        id: alignment
        RowLayout {
            spacing: 20
            CameraPreview {
                objectName: "gazeMirror"
                visible: root.on || root.saved
                shell: root.shell
                Layout.fillWidth: true
                Layout.preferredWidth: 320
                Layout.preferredHeight: Math.max(143, Math.min(222, width * 0.57))
            }
            ColumnLayout {
                Layout.fillWidth: true; Layout.preferredWidth: 365; spacing: 10
                Copy {
                    visible: root.saved
                    Layout.fillWidth: true; size: 18; strong: true; text: "Camera alignment"
                }
                Copy {
                    Layout.fillWidth: true; color: S.sub; wrapMode: Text.Wrap; lineHeight: 1.2
                    text: root.on ? "Sit where you normally work. Check that both eye markers line up." :
                        root.shell.cameraStep.action === "camera" ? "Position your camera near eye level and use even light on your face." :
                        root.shell.cameraStep.detail
                }
                Copy {
                    Layout.fillWidth: true; size: 13; wrapMode: Text.Wrap
                    visible: root.on || root.downloading
                    color: S.accent
                    text: root.downloading ? root.prefs.progress : root.prefs.mirror ? root.shell.live.alignment :
                        root.prefs.resolution + "   ·   " + root.shell.live.fps + " fps"
                }
                RowLayout {
                    spacing: 8
                    ActionButton {
                        visible: !root.saved && root.on
                        objectName: "beginCalibration"
                        primary: true; enabled: root.canCalibrate
                        small: root.width < 750
                        text: "Begin calibration"; glyph: "Calibration"
                        onClicked: desk.action("calibrate")
                    }
                    ActionButton {
                        objectName: "align"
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
                }
            }
        }
    }
    Section {
        objectName: "gazeIntro"
        visible: !root.results
        heading: "Calibrate Gaze"
        description: "Look at the light until the ring closes. Keep looking at the center as you move your head. When two dots appear, watch the filled one."
        gap: 12
        Loader {
            Layout.fillWidth: true
            active: !root.results
            sourceComponent: alignment
        }
        ReticleKey {}
        Copy {
            Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13; color: S.dim
            text: "Enter accepts a pose. Space skips head movements. P pauses, Backspace repeats a target and Esc exits."
        }
    }

    Section {
        objectName: "gazeAccuracy"
        visible: root.results
        heading: root.comparing ? "Compare with your saved calibration" : root.prefs.review ? "Check your accuracy" : ""
        description: root.comparing ?
            "New results appear above the saved ones." : ""
        gap: root.comparing ? 10 : 15
        edge: root.prefs.review ? "#49655b" : S.divider
        RowLayout {
            visible: root.saved
            Layout.fillWidth: true; spacing: 12
            ColumnLayout {
                Layout.fillWidth: true; spacing: 4
                Copy {
                    objectName: "savedGazeTitle"
                    Layout.fillWidth: true; size: 17; strong: true
                    text: "Saved gaze accuracy"
                }
                Copy {
                    visible: !root.on || root.shell.micOn
                    Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13; color: S.sub
                    text: root.on ? "Starting calibration turns off the microphone." :
                        "Start the camera to check, recenter or recalibrate."
                }
            }
            ActionButton {
                objectName: "newCalibration"
                text: "New Calibration"; glyph: "Calibration"; primary: true
                enabled: root.canCalibrate && !root.forgetting
                help: "Your current map stays saved until you accept new results."
                onClicked: desk.action("calibrate")
            }
        }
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
                objectName: "discardMap"
                text: root.prefs.calibrated ? "Keep previous" : "Discard"
                quiet: true
                onClicked: desk.action("discard")
            }
            Item { Layout.fillWidth: true }
            ActionButton {
                objectName: "retryMap"; glyph: "refresh"
                text: root.recheck ? "Repeat check" : "Try again"
                onClicked: {
                    if (root.recheck) desk.action("check")
                    else if (root.prefs.reviewMode === "recenter" && root.checked) desk.action("recenter")
                    else desk.action("calibrate")
                }
            }
            ActionButton {
                objectName: "saveMap"
                text: root.recheck ? "Save checks" : "Save calibration"
                primary: true; glyph: "check"
                onClicked: desk.action("accept")
            }
        }
        RowLayout {
            visible: root.saved && !root.forgetting
            Layout.fillWidth: true; spacing: 10
            ActionButton {
                Layout.fillWidth: true; enabled: root.canCalibrate
                objectName: "checkMap"; text: "Check again"; glyph: "refresh"
                help: root.hasPairs ? "Repeat five checks including four close pairs per display." : "Measure the current map on five fresh targets per display."
                onClicked: desk.action("check")
            }
            ActionButton {
                Layout.fillWidth: true; enabled: root.canCalibrate
                objectName: "recenter"; text: "Recenter"; glyph: "target"
                help: root.hasPairs ? "Look at each center and follow the light through the checks." : "Look at each center, then check five fresh targets."
                onClicked: desk.action("recenter")
            }
            ActionButton {
                Layout.fillWidth: true; enabled: !root.shell.busy
                objectName: "removeMap"; text: "Remove map"; glyph: "close"
                onClicked: root.forgetting = true
            }
        }
        RowLayout {
            visible: root.saved && root.forgetting
            Layout.fillWidth: true; spacing: 10
            Copy { Layout.fillWidth: true; wrapMode: Text.Wrap; text: "Delete this saved calibration?" }
            ActionButton { objectName: "keepMap"; text: "Keep"; onClicked: root.forgetting = false }
            ActionButton {
                objectName: "deleteMap"
                danger: true; text: "Delete map"
                onClicked: { root.forgetting = false; desk.action("forget") }
            }
        }
    }
    Loader {
        Layout.fillWidth: true
        active: root.saved && root.visible
        visible: active
        sourceComponent: GazeResponse { prefs: root.prefs }
    }
    PracticePanel {
        id: practice
        shell: root.shell
        visible: root.saved
    }
    Section {
        visible: !root.prefs.review
        gap: 14
        Loader {
            Layout.fillWidth: true
            active: root.saved
            visible: active
            sourceComponent: alignment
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
        OptionRow {
            title: "Calibration audio"
            detail: !root.prefs.feedback.calibration_audio ? "Muted. On-screen guidance stays visible." :
                !root.shell.audio.player ? "Install paplay or aplay for audio feedback." :
                !root.shell.audio.espeak ? "Taps only. Install eSpeak NG for instructions." :
                root.shell.audio.guideProblem || "Spoken instructions and a tap for each hold. Press M during calibration to mute."
            GuideAudio { audible: root.prefs.feedback.calibration_audio }
        }
    }
}
