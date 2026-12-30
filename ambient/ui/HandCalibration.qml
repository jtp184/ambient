import QtQuick
import QtQuick.Layouts
import "Style.js" as S

PageScroll {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var sample: desk.hands.preview
    readonly property bool running: shell.handTesting
    readonly property bool ready: prefs.models.hands === "ready"
    readonly property bool needsCamera: !shell.camera && shell.cameraStep.action !== "camera"
    readonly property bool tracking: running && prefs.hands
    readonly property bool compact: shell.height < 650 || width < 650
    readonly property bool captured: sample.captured
    readonly property string entered: name.text.trim().toLowerCase()
    readonly property var existing: prefs.hand.poses.find(p =>
        p.id.toLowerCase() === entered || p.name.toLowerCase() === entered)
    function save(replace) {
        if (desk.hands.save(name.text, prefs.hand.actions[command.currentIndex].id, replace)) {
            name.clear()
            command.currentIndex = 0
        }
    }
    onCapturedChanged: if (captured) Qt.callLater(() => {
        contentY = Math.max(0, contentHeight - height)
        name.forceActiveFocus()
    })
    readonly property var fingers: ["Thumb", "Index", "Middle", "Ring", "Little"]
    readonly property var colors: S.fingertips
    readonly property var scopes: ["auto", "either", "left", "right", "both"]
    readonly property bool wide: width >= 685
    readonly property bool capturable: sample.capturable.includes(scopes[scope.currentIndex])
    onVisibleChanged: {
        desk.hands.cameraPage(visible)
        if (!visible && running) desk.hands.practice(false)
        contentY = 0
    }
    Section {
        inset: root.compact ? 11 : 18; gap: root.compact ? 7 : 14
        OptionRow {
            title: root.captured ? "Still frame  ·  Commands off" :
                root.running ? "Hand mirror  ·  Commands off" : "Hand preview"
            detail: !root.ready ? "Get the hand model to see your own movements." :
                root.running ? "" : root.needsCamera ? root.shell.cameraStep.detail :
                "Preview starts hand tracking and stops the mic and Control. The camera stays on until you choose Stop all."
            Copy {
                objectName: "handRate"
                visible: root.tracking && !root.captured && root.sample.frame > 0 && root.shell.live.fps > 0
                Layout.minimumWidth: 48
                horizontalAlignment: Text.AlignRight
                color: S.sub; size: 13
                text: root.shell.live.fps + " fps"
            }
            ActionButton {
                objectName: "handDepth"
                visible: root.tracking && root.sample.frame > 0 && !root.sample.recording
                small: true; glyph: "scene"
                text: root.prefs.download === "depth" ? "Cancel" : "3D scene"
                help: "Explore this hand pose and its joints in the camera scene"
                onClicked: root.shell.inspectDepth("hands")
            }
            ActionButton {
                objectName: "handCameraToggle"
                visible: !root.running && root.shell.camera
                enabled: !root.prefs.review && !root.shell.busy
                small: true; quiet: true
                text: root.prefs.mirror ? "Hide mirror" : "Show mirror"
                onClicked: desk.action("mirror")
            }
            ActionButton {
                objectName: "previewHands"
                guided: root.shell.tourTarget === objectName
                text: root.running ? "End preview" : !root.ready ? "Get hand model" :
                    root.needsCamera ? root.shell.cameraStep.button : "Preview hands"
                enabled: !root.prefs.review
                small: true; primary: !root.running
                onClicked: if (root.running) desk.hands.practice(false); else root.shell.handSetup()
            }
        }
        GridLayout {
            Layout.fillWidth: true
            columns: root.wide ? 2 : 1
            rowSpacing: 8; columnSpacing: 10
            Rectangle {
                id: stage
                objectName: "handWire"
                Layout.fillWidth: true
                readonly property int spaceForControls: (root.compact ? 152 : 198) +
                    (root.captured ? 44 : 0) + (root.wide ? 0 : 104)
                Layout.preferredHeight: Math.max(root.wide ? 165 : 148,
                    Math.min(width * 0.70, root.running ? 480 : 312, root.height - spaceForControls))
                color: S.base; radius: 10
                border.color: S.line
                CameraPreview {
                    objectName: "handCamera"
                    visible: !root.running
                    anchors.fill: parent
                    shell: root.shell
                }
                Image {
                    id: mirror
                    objectName: "handMirror"
                    anchors.fill: parent; anchors.margins: 2
                    visible: root.tracking && root.sample.frame > 0
                    source: visible ? "image://session/hands/" + root.sample.frame : ""
                    fillMode: Image.PreserveAspectFit
                    cache: false
                    Accessible.name: "Mirrored camera with detected hand joints"
                }
                Copy {
                    visible: root.running && !mirror.visible
                    anchors.centerIn: parent; color: S.sub
                    text: root.tracking ? "Waiting for a camera frame…" : "Starting hand tracking…"
                }
                Repeater {
                    model: root.running ? ["left", "right"] : []
                    HandView {
                        required property string modelData
                        width: mirror.paintedWidth
                        height: mirror.paintedHeight
                        anchors.centerIn: parent
                        side: modelData
                        hand: root.tracking ? root.sample.panels[side] || null : null
                        colors: root.colors
                        running: root.running
                        aspect: root.sample.aspect
                    }
                }
            }
            GridLayout {
                Layout.preferredWidth: root.wide ? Math.min(274, root.width * 0.30) : 1
                Layout.fillWidth: !root.wide
                Layout.preferredHeight: root.wide ? stage.height : 94
                columns: root.wide ? 1 : 2
                rowSpacing: 8; columnSpacing: 8
                Repeater {
                    model: ["left", "right"]
                    PoseCard {
                        required property string modelData
                        Layout.fillWidth: true; Layout.fillHeight: true
                        Layout.preferredWidth: 1; Layout.preferredHeight: 1
                        side: modelData; sample: root.sample
                        running: root.running; capturable: root.capturable
                    }
                }
            }
        }
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: root.width < 650 ? 12 : 28
            Repeater {
                model: root.fingers
                RowLayout {
                    id: finger
                    required property string modelData
                    required property int index
                    spacing: 6
                    Rectangle {
                        width: 17; height: 17; radius: 9
                        color: root.colors[finger.index]
                        Copy { anchors.centerIn: parent; text: finger.index + 1; size: 11; strong: true; color: S.base }
                    }
                    Copy { text: finger.modelData; size: 12; color: S.sub }
                }
            }
        }
        Rectangle {
            Layout.fillWidth: true; height: root.sample.recording ? 4 : 1; color: S.divider
            Rectangle {
                visible: root.sample.recording
                height: parent.height; width: parent.width * root.sample.progress; color: S.accent
            }
        }
        OptionRow {
            title: root.sample.captured ? "Captured  ·  " + root.sample.group :
                root.sample.recording ? "Hold your pose" :
                !root.running ? "Create a gesture" :
                !root.tracking ? "Starting hand tracking…" :
                !root.sample.count ? "Show one or both hands" :
                !root.sample.valid ? "Keep your whole hand in view" :
                root.sample.uncertain && root.sample.label === "Unknown" ? "Side unclear" :
                root.sample.label === "Unknown" ? (root.sample.count === 2 ? "New two-hand pose" : "New pose") :
                root.sample.label
            detail: root.sample.captured ? root.compact ? "" : "Name your pose and choose what it does." :
                root.sample.recording ? root.sample.hint || "Hold your finger positions until the bar fills." :
                root.sample.action ? "Assigned to " + root.sample.action :
                root.sample.uncertain ? "Keep hands apart with wrists visible." :
                root.sample.count && root.sample.label !== "Unknown" ? "Off" :
                root.compact ? "" : "Try lifting one finger or combining two hand shapes."
            Picker {
                id: scope
                objectName: "poseHands"; Accessible.name: "Hands to capture"
                visible: !root.sample.captured
                enabled: !root.sample.recording
                model: ["Auto · 1 or 2 hands", ...root.prefs.hand.groups]
                implicitHeight: 36
            }
            ActionButton {
                objectName: "capturePose"
                text: root.sample.recording ? "Cancel capture" : root.sample.captured ? "Retake" : "Capture pose"
                small: true; enabled: root.tracking; primary: root.tracking && !root.sample.recording && !root.sample.captured
                onClicked: desk.hands.record(root.sample.recording ? "" : root.scopes[scope.currentIndex])
            }
        }
        RowLayout {
            visible: root.sample.captured
            Layout.fillWidth: true; spacing: 8
            Field {
                id: name; objectName: "poseName"; Accessible.name: "Gesture name"
                placeholderText: "Pose name"; maximumLength: 40; Layout.fillWidth: true; implicitWidth: 1
            }
            HandAction {
                id: command; objectName: "poseAction"
                actions: root.prefs.hand.actions
            }
            ActionButton {
                objectName: "savePose"; text: root.existing ? "Replace…" : "Save"
                primary: true; small: true; enabled: !!root.entered
                onClicked: if (root.existing) replacePose.open(); else root.save(false)
            }
        }
        Prompt {
            id: replacePose
            heading: "Replace this pose?"
            Copy {
                Layout.fillWidth: true; wrapMode: Text.Wrap
                text: root.existing ? "Update the hand shape and action for “" + root.existing.name + "”?" : ""
            }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                ActionButton { text: "Cancel"; small: true; onClicked: replacePose.close() }
                ActionButton {
                    objectName: "confirmReplacePose"
                    text: "Replace"; small: true; primary: true
                    onClicked: { replacePose.close(); root.save(true) }
                }
            }
        }
    }
}
