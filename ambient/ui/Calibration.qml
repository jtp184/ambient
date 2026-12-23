import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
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
    property bool extended: false
    property bool forgetting: false
    readonly property bool practicing: !!desk.guideState.practice
    onPracticingChanged: {
        if (!practicing && visible)
            Qt.callLater(() => { contentY = Math.max(0, Math.min(practice.y, contentHeight - height)) })
    }
    onVisibleChanged: { contentY = 0; forgetting = false }
    onResultsChanged: contentY = 0

    Section {
        visible: root.results
        heading: root.comparing ? "Compare with your saved calibration" : root.prefs.review ? "Check your accuracy" : "Saved gaze accuracy"
        description: root.comparing ?
            "Fresh results appear above the saved values. " + (root.recheck ?
            "Saving updates the checks without refitting your gaze map." : "Save to replace the map for all displays.") :
            "Measured against five separate targets per display. Smaller errors are better."
        gap: root.comparing ? 10 : 15
        edge: root.prefs.review ? "#49655b" : S.divider
        AccuracyReview {
            visible: root.prefs.review
            results: root.prefs.review ? root.prefs.accuracy : []
        }
        RowLayout {
            Layout.fillWidth: true
            Repeater {
                model: ["Display", "Hits", "Median", "90th percentile", "Available"]
                Copy { required property string modelData; Layout.fillWidth: true; Layout.preferredWidth: 120; text: modelData; size: 12; color: S.dim }
            }
        }
        Repeater {
            model: root.prefs.accuracy
            ColumnLayout {
                required property var modelData
                Layout.fillWidth: true
                spacing: root.comparing ? 7 : 12
                Rectangle { Layout.fillWidth: true; color: S.divider; height: 1 }
                RowLayout {
                    Layout.fillWidth: true
                    Copy { Layout.fillWidth: true; Layout.preferredWidth: 120; strong: true; text: modelData.name }
                    Copy { Layout.fillWidth: true; Layout.preferredWidth: 120; text: modelData.hits + " of " + modelData.total }
                    Copy { Layout.fillWidth: true; Layout.preferredWidth: 120; text: modelData.median + " px" }
                    Copy { Layout.fillWidth: true; Layout.preferredWidth: 120; text: modelData.p90 + " px" }
                    Copy {
                        Layout.fillWidth: true; Layout.preferredWidth: 120
                        text: modelData.grade; strong: true; color: modelData.grade === "Preview" ? S.amber : S.accent
                    }
                }
                RowLayout {
                    visible: root.comparing && !!modelData.saved
                    Layout.fillWidth: true
                    Repeater {
                        model: root.comparing && modelData.saved ? [
                            "Saved", modelData.saved.hits + " of " + modelData.saved.total,
                            modelData.saved.median + " px", modelData.saved.p90 + " px", modelData.saved.grade
                        ] : []
                        Copy {
                            required property string modelData
                            Layout.fillWidth: true; Layout.preferredWidth: 120
                            text: modelData; color: S.dim; size: 13
                        }
                    }
                }
            }
        }
        Copy {
            Layout.fillWidth: true
            visible: !root.prefs.review
            text: root.checked
                ? root.prefs.basis + " mapping. Window mode uses the precision lens for pointing. Preview displays never act."
                : "Try a detailed pass in even light. Keep both eyes visible. You can still save this map for Preview."
            size: 13; color: root.checked ? S.sub : S.amber; wrapMode: Text.Wrap
        }
        RowLayout {
            visible: root.prefs.review
            Layout.fillWidth: true
            ActionButton { objectName: "discardMap"; text: root.prefs.calibrated ? "Keep previous" : "Discard"; quiet: true; onClicked: desk.action("discard") }
            Item { Layout.fillWidth: true }
            ActionButton {
                objectName: "retryMap"; glyph: "refresh"
                text: root.recheck ? "Repeat check" : root.checked || root.extended ? "Try again" : "Try detailed"
                onClicked: {
                    if (root.recheck) desk.action("check")
                    else if (root.prefs.reviewMode === "recenter" && root.checked) desk.action("recenter")
                    else {
                        if (!root.checked) root.extended = true
                        desk.action(root.extended ? "detailed" : "calibrate")
                    }
                }
            }
            ActionButton { objectName: "saveMap"; text: root.recheck ? "Save checks" : "Save calibration"; primary: true; glyph: "check"; onClicked: desk.action("accept") }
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
                objectName: "checkMap"; text: "Check again"; glyph: "Calibration"
                help: "Measure the current map on five fresh targets per display."
                onClicked: desk.action("check")
            }
            ActionButton {
                enabled: root.on
                objectName: "recenter"; text: "Recenter"; glyph: "target"
                help: "Look at each center, then check five fresh targets."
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
        gap: 18
        RowLayout {
            Layout.fillWidth: true; spacing: 24
            Rectangle {
                Layout.fillWidth: true
                Layout.preferredWidth: 370
                Layout.preferredHeight: Math.min(240, Math.max(165, width * 0.60))
                radius: 11
                color: "#101518"; border.color: S.line
                Image {
                    anchors.fill: parent; anchors.margins: 4
                    fillMode: Image.PreserveAspectFit
                    cache: false
                    visible: root.prefs.mirror && root.shell.live.frame > 0
                    source: visible ? "image://session/camera/" + root.shell.live.frame : ""
                }
                ColumnLayout {
                    visible: !root.prefs.mirror || !root.shell.live.frame
                    anchors.centerIn: parent
                    spacing: 13
                    Glyph { Layout.alignment: Qt.AlignHCenter; name: "camera"; width: 32; color: S.dim }
                    Copy {
                        Layout.alignment: Qt.AlignHCenter
                        text: root.on ? root.prefs.mirror ? "Aligning camera…" : "Mirror hidden" : root.shell.busy ? "Starting camera…" : "Camera off"
                        color: S.dim; size: 14
                    }
                }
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
        OptionRow {
            title: "Camera framing"
            detail: "Choose Close for a distant face or Wide for more room to move. Each framing has its own calibration."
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
        heading: root.results ? "New calibration" : "Follow the dots"
        description: "Look at each dot until its ring fills. Follow with your eyes and let your head turn naturally between displays. The microphone turns off during calibration."
        gap: 18
        OptionRow {
            title: "Detailed pass"
            detail: (root.extended ? "17" : "9") + " targets and 5 checks per display  ·  About " + ((root.extended ? 25 : 16) * root.screens) + " seconds"
            Toggle {
                objectName: "detailed"
                Accessible.name: "Detailed pass"
                checked: root.extended
                onToggled: root.extended = checked
            }
        }
        RowLayout {
            Layout.fillWidth: true
            Copy {
                Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13; color: S.dim
                text: "Backspace repeats a target. Esc stops."
            }
            ActionButton {
                objectName: "beginCalibration"
                primary: true; enabled: root.on && root.prefs.layoutOK
                text: "Begin calibration"; glyph: "Calibration"
                onClicked: desk.action(root.extended ? "detailed" : "calibrate")
            }
        }
    }
    OptionRow {
        visible: !root.results && !root.prefs.review
        title: "Private to this setup"
        detail: "Only the fitted map and accuracy numbers are saved, matched to your camera, resolution and displays."
        glyph: "shield"
    }
}
