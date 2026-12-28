import QtQuick
import QtQuick.Layouts
import "Style.js" as S

// A pointer rehearsal local to this illustration. Nothing here calls the
// desktop bridge, reads a target, captures a screen or changes input state.
Rectangle {
    id: root
    objectName: "tourDemo"
    property string phase: "idle"
    property real hold: 0
    readonly property bool aiming: phase === "aim"
    readonly property bool ready: phase === "ready"
    readonly property bool confirming: phase === "confirm"
    readonly property bool done: phase === "done"
    readonly property bool playing: aiming || ready || confirming
    readonly property bool compact: height < 295
    implicitHeight: 210
    color: S.surface; border.color: S.line; radius: 14
    onVisibleChanged: if (!visible) reset()
    function reset(cancelled = false) {
        settle.stop()
        phase = cancelled ? "cancelled" : "idle"
        hold = 0
    }
    function advance() {
        if (confirming) {
            phase = "done"
        } else if (ready) {
            phase = "confirm"
        } else if (!aiming) {
            phase = "aim"
            settle.restart()
        }
    }
    SequentialAnimation {
        id: settle
        PropertyAction { target: root; property: "hold"; value: 0 }
        PauseAnimation { duration: 500 }
        NumberAnimation { target: root; property: "hold"; from: 0; to: 1; duration: 950 }
        ScriptAction { script: root.phase = "ready" }
    }
    ColumnLayout {
        anchors.fill: parent; anchors.margins: root.compact ? 12 : 18
        spacing: root.compact ? 10 : 16
        Rectangle {
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.minimumHeight: 94
            radius: 10; color: "#111c20"; border.color: "#284044"; clip: true
            Canvas {
                anchors.fill: parent
                onWidthChanged: requestPaint()
                onHeightChanged: requestPaint()
                onPaint: {
                    const c = getContext("2d")
                    c.reset()
                    c.fillStyle = "#29433f"
                    for (let x=width/2%22; x<width; x+=22)
                        for (let y=height/2%22; y<height; y+=22) c.fillRect(x,y,1.6,1.6)
                }
            }
            Row {
                anchors.left: parent.left; anchors.top: parent.top; anchors.margins: 12
                spacing: 7
                Glyph { name: "eye"; width: 17; color: S.accent }
                Copy { text: "Simulated gaze"; size: 12; strong: true; color: S.accent }
            }
            Rectangle {
                id: target
                width: Math.min(parent.height - 24, 104); height: width; radius: 14
                anchors.verticalCenter: parent.verticalCenter
                x: parent.width * 0.68 - width/2
                color: root.done ? S.wash : S.raised
                border.width: root.confirming || root.done ? 2 : 1
                border.color: root.confirming ? S.amber : root.done ? S.accent : "#506464"
                Glyph {
                    anchors.centerIn: parent; width: 31
                    name: root.done ? "check" : "target"
                    color: root.done ? S.accent : S.sub
                    visible: !root.playing
                }
            }
            Glyph {
                name: "point"; width: root.compact ? 22 : 29; color: S.text
                x: root.done ? target.x + target.width/2 + 6 : parent.width*0.27
                y: parent.height/2 + 5
                Behavior on x { enabled: root.done; NumberAnimation { duration: 230 } }
            }
            CalibrationReticle {
                objectName: "demoReticle"
                anchors.centerIn: target
                width: Math.min(52, target.width - 12)
                visible: root.playing
                status: root.hold > 0 ? "hold" : "aim"
                progress: root.hold
            }
        }
        RowLayout {
            Layout.fillWidth: true
            spacing: 10
            ColumnLayout {
                Layout.fillWidth: true; spacing: 4
                Copy {
                    objectName: "demoPrompt"
                    Layout.fillWidth: true; wrapMode: Text.Wrap
                    size: root.compact ? 14 : 16; strong: true
                    text: root.aiming ? "Wait for the mint ring to close" :
                          root.ready ? "Press Enter to choose the target" :
                          root.confirming ? "Press Enter again to confirm" :
                          root.done ? "Only the example pointer moved" :
                          root.phase === "cancelled" ? "Cancelled. The pointer stayed put." :
                          "Choose Point to begin"
                }
                Copy {
                    Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13; color: S.sub
                    text: root.aiming ? "Amber brackets mean Ambient is still finding your aim." :
                          root.ready ? "A closed ring means your gaze is steady." :
                          root.confirming ? "Check the outlined target. Esc cancels." :
                          root.done ? "In Preview, you can also practice with your own gaze." :
                          "We’ll simulate looking at the square on the right."
                }
            }
            ActionButton {
                objectName: "cancelDemo"
                visible: root.playing; small: true; quiet: true
                text: "Cancel"
                onClicked: root.reset(true)
            }
            ActionButton {
                objectName: "demoPoint"
                enabled: !root.aiming; primary: !root.done; small: root.compact
                text: root.aiming ? "Aiming…" : root.ready ? "Choose target" :
                      root.confirming ? "Confirm" : root.done ? "Try again" : "Point"
                glyph: root.confirming ? "check" : root.playing ? "target" : root.done ? "refresh" : "point"
                onClicked: root.advance()
            }
        }
    }
}
