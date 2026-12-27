import QtQuick
import QtQuick.Layouts
import "Style.js" as S

Item {
    id: root
    required property var trial
    required property var display
    required property var live
    readonly property real sx: width / (trial.width || width)
    readonly property real sy: height / (trial.height || height)
    readonly property bool aiming: live.valid && live.screen === display.name
    readonly property bool ready: aiming && live.ready
    readonly property bool direct: trial.method === "Direct"
    readonly property bool enlarged: trial.zoom > 1
    readonly property bool second: trial.zoom >= 8
    readonly property var goal: (trial.squares || []).find(s => s.goal)
    readonly property bool low: !!goal && (goal.y + trial.size / 2 - trial.top) * sy > height / 2
    readonly property string hint: {
        if (trial.feedback) return trial.feedback
        if (trial.outside) return second ? "Target outside view   ·   Z to step back" : "Target outside view   ·   Space to skip"
        const goal = trial.switched ? "the new mint square" : "the mint square"
        if (direct) return "G    Point at " + goal
        if (!enlarged) return "Z    Enlarge " + goal
        return "G    Point       Z    " + (second ? "Step back" : "Zoom again")
    }
    clip: true

    Shortcut { sequence: "G"; autoRepeat: false; onActivated: desk.action("point") }
    Shortcut { sequence: "Z"; autoRepeat: false; onActivated: desk.action("lens") }
    Shortcut { sequence: "Space"; autoRepeat: false; onActivated: desk.action("skip") }

    // Draw only the practice grid. The transform is the inverse of Lens.project.
    Repeater {
        model: root.trial.squares || []
        Rectangle {
            required property var modelData
            x: (modelData.x - root.trial.left) * root.sx
            y: (modelData.y - root.trial.top) * root.sy
            width: root.trial.size * root.sx
            height: root.trial.size * root.sy
            color: modelData.goal ? S.accent : "#243138"
            border.width: modelData.goal ? 0 : Math.max(1, root.sx)
            border.color: "#657680"
            Rectangle {
                visible: parent.modelData.goal
                anchors.centerIn: parent
                width: Math.min(parent.width, parent.height) * 0.22
                height: width; radius: width / 2; color: S.ink
            }
        }
    }
    GazeRing {
        objectName: "practiceReticle"
        marker: root.live.marker
        visible: marker.screen === root.display.name && !root.trial.feedback
        x: (marker.x || 0) - root.display.x - width / 2
        y: (marker.y || 0) - root.display.y - height / 2
    }
    Rectangle {
        readonly property var landing: root.trial.landing || []
        visible: landing.length === 2
        x: (landing[0] || 0) - width / 2
        y: (landing[1] || 0) - height / 2
        width: 14; height: 14; radius: 7
        color: root.trial.hit ? "white" : S.amber
        border.color: S.ink; border.width: 3
    }

    Rectangle {
        anchors.horizontalCenter: parent.horizontalCenter
        y: root.low ? 20 : root.height - height - 20
        width: Math.min(root.width - 32, Math.max(360, tips.implicitWidth + 52))
        height: tips.implicitHeight + 27
        color: S.rail; border.color: S.line; radius: 14
        ColumnLayout {
            id: tips
            anchors.centerIn: parent
            width: parent.width - 36
            spacing: 8
            RowLayout {
                Layout.fillWidth: true; spacing: 8
                Glyph { name: root.direct ? "point" : "lens"; color: S.accent; width: 18 }
                Copy {
                    strong: true; size: 14; color: S.accent
                    text: (root.trial.method || "") + (root.enlarged ? "   ·   " + root.trial.zoom + "×" : "")
                }
                Copy {
                    Layout.fillWidth: true; horizontalAlignment: Text.AlignRight
                    color: S.dim; size: 13
                    text: root.trial.number + " of " + root.trial.total + "    ·    " + root.trial.size + " px"
                }
            }
            Copy {
                Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                text: root.hint; strong: true; size: 18
                wrapMode: Text.Wrap
                color: root.trial.feedback ? root.trial.hit ? S.accent : S.amber : S.text
            }
            Copy {
                Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                visible: !root.trial.feedback
                color: root.ready ? S.accent : S.sub; size: 14
                text: (root.aiming || !root.live.valid ? root.live.status : "Look at this display") +
                      (root.enlarged ? "    ·    " + root.live.practiceSeconds + "s" : "")
            }
        }
    }
    RowLayout {
        anchors.left: parent.left; anchors.right: parent.right
        anchors.margins: 18
        y: root.low ? root.height - height - 15 : 15
        spacing: 10
        Glyph { name: "camera"; width: 17; color: S.accent }
        Copy { text: "Preview   ·   Camera on"; size: 13; color: S.accent }
        Item { Layout.fillWidth: true }
        ActionButton {
            text: "Skip   Space"; small: true; quiet: true
            enabled: !root.trial.feedback; onClicked: desk.action("skip")
        }
        ActionButton { text: "Exit   Esc"; small: true; onClicked: desk.action("cancel") }
        ActionButton { text: "Stop all"; small: true; danger: true; onClicked: desk.action("stop") }
    }
}
