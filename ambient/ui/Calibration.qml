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
    readonly property bool setup: prefs.models.gaze === "missing"
    readonly property bool downloading: prefs.download === "gaze"
    readonly property bool present: prefs.cameras.length > 0
    readonly property bool checked: prefs.accuracy.some(a => a.grade !== "Preview")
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
        heading: root.prefs.review ? "Check your accuracy" : "Gaze accuracy"
        description: "Measured against five separate targets per display. Smaller errors are better."
        gap: 15
        edge: root.prefs.review ? "#49655b" : S.divider
        AccuracyReview {
            visible: root.prefs.review
            results: root.prefs.review ? root.prefs.accuracy : []
        }
        RowLayout {
            Layout.fillWidth: true
            Repeater {
                model: ["Display", "Checks", "Median error", "90th percentile", "Available"]
                Copy { required property string modelData; Layout.fillWidth: true; Layout.preferredWidth: 120; text: modelData; size: 12; color: S.dim }
            }
        }
        Repeater {
            model: root.prefs.accuracy
            ColumnLayout {
                required property var modelData
                Layout.fillWidth: true
                spacing: 12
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
            ActionButton { text: root.prefs.calibrated ? "Keep previous" : "Discard"; quiet: true; onClicked: desk.action("discard") }
            Item { Layout.fillWidth: true }
            ActionButton { text: root.checked || root.extended ? "Try again" : "Try detailed"; glyph: "refresh"; onClicked: { if (!root.checked) root.extended = true; desk.action(root.extended ? "detailed" : "calibrate") } }
            ActionButton { objectName: "saveMap"; text: "Save calibration"; primary: true; glyph: "check"; onClicked: desk.action("accept") }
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
                          !root.prefs.layoutOK ? "The display layout has changed. Review the outputs in Settings." :
                          root.prefs.level < 2 ? "Choose Watching or Attentive in Tracking to use your camera." :
                          root.prefs.models.gaze === "mismatch" ? "Check the gaze model file in Settings." :
                          root.setup ? "Get the 3.8 MB gaze model to begin. Images stay in memory on your computer." :
                          root.present ? "Position your camera near eye level and use even light on your face." :
                          "Connect a webcam to check the framing and begin calibration."
                }
                Copy {
                    Layout.fillWidth: true; size: 13; wrapMode: Text.Wrap
                    visible: root.on || root.downloading
                    color: S.accent
                    text: root.downloading ? root.prefs.progress : root.prefs.mirror ? root.shell.live.alignment : root.prefs.resolution + "   ·   " + root.shell.live.fps + " fps"
                }
                ActionButton {
                    objectName: "align"
                    text: root.on ? root.prefs.mirror ? "Hide mirror" : "Show mirror" :
                          root.downloading || root.shell.busy ? "Cancel" :
                          !root.prefs.layoutOK ? "Review displays" :
                          root.prefs.level < 2 || root.prefs.models.gaze === "mismatch" ? "Open settings" :
                          root.setup ? "Get gaze model" : !root.present ? "Refresh devices" : "Start camera"
                    glyph: root.on ? "eye" : root.downloading || root.shell.busy ? "close" : root.setup ? "download" : root.present ? "camera" : "refresh"
                    primary: !root.on && !root.downloading && !root.shell.busy
                    small: root.on
                    onClicked: {
                        if (root.on) desk.action("mirror")
                        else if (root.downloading) desk.action("cancel-download")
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
