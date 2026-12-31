import QtQuick
import QtQuick.Layouts
import "Style.js" as S

Rectangle {
    id: root
    required property var shell
    required property real leading
    readonly property var frame: desk.workspace.frame
    readonly property var eyes: frame.eyes || []
    readonly property var hands: shell.prefs.hands ? frame.panels || {} : {}
    readonly property int count: Object.keys(hands).length
    readonly property var marker: shell.live.marker
    readonly property var display: shell.prefs.screens.find(s => s.name === marker.screen)
    objectName: "workspaceMirror"
    radius: 16; color: "#141b20"; border.color: S.line

    RowLayout {
        anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
        anchors.margins: 12; anchors.leftMargin: root.leading + 12
        height: 35; spacing: 8
        Glyph { name: "eye"; width: 17; color: root.eyes.length ? S.accent : S.dim }
        Copy {
            objectName: "workspaceGaze"
            Layout.fillWidth: true
            color: root.eyes.length ? S.accent : S.sub; size: 13; strong: true
            text: !root.shell.camera ? root.shell.busy ? "Starting camera…" : "Gaze off" :
                !root.eyes.length ? root.shell.live.alignment :
                root.shell.live.valid && root.display ? S.label(root.display.label) + "   ·   " + root.shell.live.status :
                root.shell.live.alignment
        }
        ActionButton {
            visible: !root.shell.prefs.hands
            objectName: "setupHands"
            small: true; quiet: true; glyph: "hand"
            text: root.shell.prefs.changingHands ? "Updating…" : "Set up hands"
            enabled: !root.shell.prefs.changingHands && !root.shell.requesting
            tint: S.sub
            onClicked: root.shell.calibrate(3)
        }
        Glyph { visible: root.shell.prefs.hands; name: "hand"; width: 17; color: root.count ? S.accent : S.dim }
        Copy {
            visible: root.shell.prefs.hands
            text: root.count === 1 ? "1 hand" : root.count + " hands"
            size: 13; color: root.count ? S.accent : S.sub; strong: true
        }
    }
    Rectangle {
        anchors.left: parent.left; anchors.right: parent.right
        anchors.top: parent.top; anchors.topMargin: 57
        anchors.bottom: meter.top
        anchors.leftMargin: 1; anchors.rightMargin: 1
        color: "#0b1013"; clip: true

        Image {
            id: mirror
            objectName: "workspacePhoto"
            anchors.fill: parent
            fillMode: Image.PreserveAspectFit
            cache: false
            visible: !!root.frame.version
            source: visible ? "image://session/workspace/" + root.frame.version : ""
            Accessible.name: "Mirrored camera with gaze and hand tracking"
        }
        ColumnLayout {
            visible: !mirror.visible
            anchors.centerIn: parent; spacing: 9
            Glyph { Layout.alignment: Qt.AlignHCenter; name: "camera"; width: 30; color: S.dim }
            Copy {
                Layout.alignment: Qt.AlignHCenter
                text: root.shell.camera ? "Waiting for a camera frame…" : root.shell.busy ?
                    "Starting camera…" : "Camera off"
                color: S.sub; strong: true
            }
            Copy {
                visible: !root.shell.camera && !root.shell.busy
                Layout.alignment: Qt.AlignHCenter
                text: "Start the camera to see tracking here."
                size: 13; color: S.dim
            }
        }

        // Map both rigs to the same painted image, excluding letterboxing.
        Item {
            id: marks
            anchors.centerIn: parent
            width: mirror.paintedWidth; height: mirror.paintedHeight
            visible: mirror.visible
            clip: true
            readonly property real span: root.eyes.length === 2 ?
                Math.hypot((root.eyes[0][0] - root.eyes[1][0]) * width,
                           (root.eyes[0][1] - root.eyes[1][1]) * height) : 0
            Repeater {
                model: 2
                Canvas {
                    required property int index
                    objectName: "eyeMarker" + index
                    readonly property var point: root.eyes[index]
                    visible: !!point
                    width: Math.max(22, marks.span * 0.78); height: width * 0.72
                    x: point ? point[0] * marks.width - width / 2 : 0
                    y: point ? point[1] * marks.height - height / 2 : 0
                    rotation: root.eyes.length === 2 ?
                        Math.atan2((root.eyes[0][1] - root.eyes[1][1]) * marks.height,
                                   (root.eyes[0][0] - root.eyes[1][0]) * marks.width) * 180 / Math.PI : 0
                    onWidthChanged: requestPaint()
                    onVisibleChanged: if (visible) requestPaint()
                    onPaint: {
                        const c = getContext("2d")
                        c.reset()
                        c.translate(width / 2, height / 2)
                        c.scale(1, height / width)
                        c.lineCap = "round"
                        for (const outline of [true, false]) {
                            c.strokeStyle = outline ? S.ink : S.accent
                            c.lineWidth = outline ? 4.5 : 2
                            for (const a of [0, Math.PI]) {
                                c.beginPath()
                                c.arc(0, 0, width / 2 - 3, a - 0.96, a + 0.96)
                                c.stroke()
                            }
                        }
                    }
                }
            }
            Repeater {
                model: ["left", "right"]
                HandView {
                    required property string modelData
                    objectName: "workspaceHand-" + modelData
                    anchors.fill: parent
                    side: modelData
                    hand: root.hands[side] || null
                    colors: S.fingertips
                    running: true
                    aspect: root.frame.aspect || 1
                }
            }
        }
        // The point is on a display, in a different coordinate system from
        // the mirrored eyes. Use the same hold ring as the Monitors view.
        Rectangle {
            objectName: "workspaceTarget"
            visible: mirror.visible && root.eyes.length === 2 && root.shell.live.valid && !!root.display
            anchors.bottom: parent.bottom; anchors.right: parent.right
            anchors.margins: 12
            readonly property real aspect: root.display ? root.display.width / root.display.height : 1
            width: Math.min(120, parent.width * 0.22, parent.height * 0.33 * aspect)
            height: width / aspect
            radius: 5; color: "#c010191d"; border.color: "#849d9d"
            Accessible.name: "Gaze position on " + (root.display ? root.display.label : "")
            GazeRing {
                objectName: "workspaceReticle"
                marker: root.marker
                width: 18
                x: root.display ? (marker.x - root.display.x) / root.display.width * parent.width - width / 2 : 0
                y: root.display ? (marker.y - root.display.y) / root.display.height * parent.height - height / 2 : 0
            }
        }
    }
    InputSpectrum {
        id: meter
        anchors.left: parent.left; anchors.right: parent.right; anchors.bottom: parent.bottom
        height: root.height < 360 ? 61 : 82
        shell: root.shell
    }
}
