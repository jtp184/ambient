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
    readonly property bool flying: !!guide.trail && guide.trail.length > 0

    Shortcut { sequence: "P"; autoRepeat: false; onActivated: desk.action("pause-guide") }
    Shortcut { sequence: "Space"; enabled: root.posing && !root.paused; autoRepeat: false; onActivated: desk.action("skip") }

    Shortcut {
        sequences: ["Return", "Enter"]
        enabled: root.posing && !root.paused && root.guide.status === "adjust"
        autoRepeat: false
        onActivated: desk.action("confirm-pose")
    }

    // One moving point of attention. The trail fades into the stationary
    // ring before collection and stays off for the close eye movements.
    Repeater {
        model: 7
        Rectangle {
            required property int index
            readonly property var point: root.flying ? root.guide.trail[index] : null
            visible: !!point && !root.paused
            width: 14 - 1.5 * index; height: width; radius: width / 2
            color: Qt.alpha(dot.tint, (7 - index) * 0.07)
            x: (point ? point[0] : 0) * root.width - radius
            y: (point ? point[1] : 0) * root.height - radius
        }
    }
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
    CalibrationReticle {
        id: dot
        objectName: "calibrationDot"
        visible: !root.paused
        width: root.paired ? 42 : root.flying ? 60 : 82
        x: (root.guide.x || 0) * root.width - width / 2
        y: (root.guide.y || 0) * root.height - height / 2
        status: root.guide.status || "aim"
        progress: status === "adjust" ? root.guide.poseProgress || 0 : holding ? root.guide.progress || 0 : 0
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
            objectName: "poseHint"
            text: root.guide.status === "aim" && root.guide.hint === root.guide.instruction ?
                  "Look at the center of the dot" : root.guide.hint || ""
            color: dot.tint; size: 16
        }
        RowLayout {
            Layout.alignment: Qt.AlignHCenter
            spacing: 12
            ActionButton {
                objectName: "confirmPose"
                // Keep Skip in one place as the head crosses the threshold.
                enabled: root.guide.status === "adjust"
                Layout.preferredWidth: 180
                small: true; glyph: "check"; text: root.guide.manual ? "Using this pose" : "Use this pose   Enter"
                help: "Accept this head position and measure a fresh, steady hold"
                onClicked: desk.action("confirm-pose")
            }
            ActionButton {
                objectName: "skipPoses"
                small: true; text: "Skip head movements   Space"
                help: "Skip the remaining movements on this display"
                onClicked: desk.action("skip")
            }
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
            text: root.guide.hint || ""; color: dot.tint
        }
        Copy {
            Layout.alignment: Qt.AlignHCenter; color: S.sub
            text: (root.guide.cue ? root.guide.cue + "   ·   " : "") +
                root.guide.phase + "   ·   " + root.guide.number + " of " + root.guide.total
        }
    }
}
