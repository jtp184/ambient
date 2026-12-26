import QtQuick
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
    Layout.fillWidth: true
    spacing: 5
    Repeater {
        model: row.cells
        Copy {
            required property string modelData
            required property int index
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
