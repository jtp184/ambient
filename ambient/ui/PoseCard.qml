import QtQuick
import QtQuick.Layouts
import "Style.js" as S

Rectangle {
    id: root
    required property string side
    required property var sample
    required property bool running
    required property bool capturable
    readonly property var hand: running ? sample.panels[side] || null : null
    readonly property bool detected: !!hand && hand.wire.length === 21
    readonly property bool matched: detected && !!hand.label
    readonly property string title: !running ? (side === "left" ? "Open palm" : "Closed fist") :
        !detected ? S.label(side) + " hand" : matched ? hand.label :
        sample.count === 2 ? "Two-hand pose" : hand.side ? S.label(side) + " hand" : "One hand"
    readonly property string status: !running ? "Example" : !detected ? "Waiting" :
        sample.captured ? "Captured" : sample.recording && capturable ? "Hold steady" :
        matched ? (hand.side ? S.label(side) + " · " : "") + "Recognized" :
        capturable ? "Ready to capture" : !hand.side ? "Side unclear" :
        !sample.capturable.length ? "Show whole hand" : "Check hand choice"
    objectName: side + "Pose"
    Accessible.name: title + ". " + status
    radius: 10; color: S.base
    border.color: matched || (sample.captured && detected) ? S.accent : S.divider
    RowLayout {
        anchors.fill: parent; anchors.margins: 7
        spacing: 8
        Item {
            Layout.preferredWidth: Math.max(44, Math.min(root.width * 0.36, root.height - 14, 130))
            Layout.fillHeight: true
            HandView {
                anchors.fill: parent
                side: root.side; hand: root.hand
                colors: S.fingertips; running: root.running
                illustration: true; aspect: root.sample.aspect
            }
            Glyph {
                visible: root.running && !root.detected
                anchors.centerIn: parent
                name: "hand"; color: S.dim; width: 26
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            spacing: 4
            Copy {
                Layout.fillWidth: true
                size: 13; strong: true; text: root.title
                wrapMode: Text.Wrap; maximumLineCount: root.height > 84 ? 2 : 1
            }
            Copy {
                Layout.fillWidth: true
                size: 12; text: root.status
                color: root.matched || (root.detected && (root.capturable || root.sample.captured)) ?
                    S.accent : root.detected ? S.amber : S.dim
                wrapMode: Text.Wrap; maximumLineCount: 2
            }
        }
    }
}
