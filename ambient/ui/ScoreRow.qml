import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "Style.js" as S

// Keep measurements aligned across gaze checks and pointing practice.
RowLayout {
    id: row
    required property var cells
    property bool header: false
    property bool saved: false
    property int emphasis: cells.length - 1
    property bool warning: false
    property var hints: ({})
    Layout.fillWidth: true
    spacing: 5
    Repeater {
        model: row.cells
        Copy {
            required property string modelData
            required property int index
            readonly property string hint: row.header ? row.hints[modelData] || "" : ""
            objectName: row.header ? "score-" + modelData : ""
            Accessible.description: hint
            HoverHandler { id: hover; enabled: !!parent.hint; cursorShape: Qt.WhatsThisCursor }
            ToolTip.visible: hover.hovered && !!hint
            ToolTip.delay: 350
            ToolTip.text: hint
            Layout.fillWidth: true
            Layout.preferredWidth: index === 0 ? 110 : index === 1 ? 60 : 88
            text: modelData
            size: row.header ? 12 : row.saved ? 13 : 14
            strong: !row.header && !row.saved && (index === 0 || index === row.emphasis)
            color: row.header || row.saved ? S.dim : index !== row.emphasis ? S.text :
                   row.warning ? S.amber : S.accent
        }
    }
}
