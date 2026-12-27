import QtQuick
import QtQuick.Layouts
import "Style.js" as S

// Match feedback is independent of the editor and never dispatches a command.
Rectangle {
    id: root
    required property var shell
    readonly property var hint: shell.live.tune
    readonly property var last: desk.whistles.latest
    readonly property string test: desk.whistles.trace.pattern || ""
    readonly property bool hearing: !!hint.pattern
    readonly property string pattern: hint.pattern || last.pattern || test
    readonly property var binding: S.whistleBinding(shell.prefs.whistle, pattern)
    readonly property bool tune: pattern.includes("-")
    readonly property color tint: hearing ? S.accent : last.kind === "error" ? S.red :
        !binding.assigned || last.kind === "confirm" || last.kind === "cancel" ? S.amber : S.accent
    signal assign(string pattern)
    visible: !!pattern
    Layout.fillWidth: true
    implicitHeight: content.implicitHeight + 24
    color: Qt.alpha(tint, 0.08); radius: 10; border.color: Qt.alpha(tint, 0.32)
    RowLayout {
        id: content
        anchors.left: parent.left; anchors.right: parent.right; anchors.margins: 16
        anchors.verticalCenter: parent.verticalCenter
        spacing: 16
        TuneLine {
            pattern: root.pattern; tint: root.tint
            heard: root.hearing ? root.hint.count : notes.length
            Layout.preferredWidth: root.tune ? 92 : 68
        }
        ColumnLayout {
            Layout.fillWidth: true; spacing: 3
            Copy {
                objectName: "whistleMatch"
                Layout.fillWidth: true; strong: true; wrapMode: Text.Wrap
                text: root.hearing ? root.hint.title : S.whistleLabel(root.pattern) + "  →  " +
                      (root.last.name || root.binding.name)
            }
            Copy {
                objectName: "whistleOutcome"
                Layout.fillWidth: true; wrapMode: Text.Wrap; color: root.tint; size: 13
                text: root.hearing ? root.hint.detail : root.last.pattern ? "Last heard   ·   " + root.last.outcome :
                      "Last test   ·   " + root.binding.use
            }
        }
        ActionButton {
            objectName: "assignUnmatched"
            visible: !root.hearing && root.tune && !root.binding.assigned
            text: "Assign"; glyph: "plus"; small: true
            onClicked: root.assign(root.pattern)
        }
    }
    Rectangle {
        visible: root.hearing && root.hint.complete
        anchors.bottom: parent.bottom; anchors.left: parent.left; anchors.margins: 6
        height: 3; radius: 2; color: S.accent
        width: (parent.width - 12) * Math.min(1, root.hint.pause || 0)
    }
}
