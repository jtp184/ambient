import QtQuick
import QtQuick.Layouts
import "Style.js" as S

Item {
    id: root
    required property var guide
    required property bool low
    readonly property bool posing: !!guide.pose
    readonly property bool paired: !!guide.neighbor && guide.neighbor.length === 2
    readonly property bool paused: !!guide.paused

    Shortcut { sequence: "P"; autoRepeat: false; onActivated: desk.action("pause-guide") }
    Shortcut { sequence: "Space"; enabled: root.posing && !root.paused; autoRepeat: false; onActivated: desk.action("skip") }

    // The two dot centers stay fixed as the filled one changes sides.
    Rectangle {
        objectName: "calibrationNeighbor"
        visible: root.paired && !root.paused
        x: (root.paired ? root.guide.neighbor[0] : 0) * root.width - width / 2
        y: (root.paired ? root.guide.neighbor[1] : 0) * root.height - height / 2
        width: 28; height: 28; radius: 14
        border.width: 1.5; border.color: "#58656b"; color: "transparent"
        Rectangle {
            anchors.centerIn: parent; width: 10; height: 10; radius: 5
            border.color: S.dim; border.width: 1.5; color: "transparent"
        }
    }
    Item {
        id: dot
        objectName: "calibrationDot"
        visible: !root.paused
        width: root.paired ? 42 : 82
        height: width
        x: (root.guide.x || 0) * root.width - width / 2
        y: (root.guide.y || 0) * root.height - height / 2
        Rectangle { anchors.fill: parent; radius: width / 2; color: "#132b29" }
        Rectangle { width: parent.width * 0.6; height: width; radius: width / 2; anchors.centerIn: parent; color: "#265046" }
        Rectangle { anchors.centerIn: parent; width: root.paired ? 12 : 18; height: width; radius: width / 2; color: S.accent }
        Rectangle { anchors.centerIn: parent; width: root.paired ? 4 : 6; height: width; radius: width / 2; color: S.ink }
        Canvas {
            anchors.fill: parent
            property real progress: root.guide.progress || 0
            onProgressChanged: requestPaint()
            onPaint: {
                const ctx = getContext("2d")
                ctx.clearRect(0, 0, width, height)
                ctx.lineWidth = root.paired ? 2.5 : 3.25
                ctx.lineCap = "round"
                ctx.strokeStyle = S.accent
                ctx.beginPath()
                ctx.arc(width / 2, height / 2, width * 0.4, -Math.PI / 2, -Math.PI / 2 + Math.PI * 2 * progress)
                ctx.stroke()
            }
        }
    }

    // Keep instructions close to the fixation instead of pulling the eyes
    // to the edge of the screen while the head changes direction.
    Copy {
        objectName: "poseInstruction"
        visible: root.posing && !root.paused
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.bottom: dot.top; anchors.bottomMargin: 24
        width: parent.width - 36; horizontalAlignment: Text.AlignHCenter
        text: root.guide.instruction || ""; size: 21; strong: true; wrapMode: Text.Wrap
    }
    ColumnLayout {
        visible: root.posing && !root.paused
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: dot.bottom; anchors.topMargin: 20
        spacing: 14
        Copy {
            Layout.alignment: Qt.AlignHCenter
            text: root.guide.hint === root.guide.instruction ? "Keep your eyes on the dot" : root.guide.hint || ""
            color: root.guide.progress ? S.accent : S.sub; size: 16
        }
        ActionButton {
            objectName: "skipPoses"
            Layout.alignment: Qt.AlignHCenter
            small: true; text: "Skip head movements   Space"
            help: "Skip the remaining movements on this display"
            onClicked: desk.action("skip")
        }
    }
    ColumnLayout {
        anchors.centerIn: parent
        visible: root.paused
        spacing: 12
        Copy { Layout.alignment: Qt.AlignHCenter; text: "Calibration paused"; size: 22; strong: true }
        Copy { Layout.alignment: Qt.AlignHCenter; text: "Press P to restart this dot."; color: S.sub }
    }
    ColumnLayout {
        visible: !root.paused
        anchors.horizontalCenter: parent.horizontalCenter
        readonly property int inset: root.width < 1080 ? 76 : 30
        y: root.low ? inset : parent.height - height - inset
        spacing: 8
        Copy {
            visible: !root.posing
            Layout.alignment: Qt.AlignHCenter; size: 17; strong: true
            text: root.guide.hint || ""
        }
        Copy {
            Layout.alignment: Qt.AlignHCenter; color: S.sub
            text: root.guide.phase + "   ·   " + root.guide.number + " of " + root.guide.total
        }
    }
}
