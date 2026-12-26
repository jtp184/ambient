import QtQuick
import QtQuick.Layouts
import "Style.js" as S

Rectangle {
    id: root
    default property alias body: stack.data
    property string heading: ""
    property string description: ""
    property int gap: 15
    property int inset: 21
    property color edge: S.divider
    Layout.fillWidth: true
    implicitHeight: stack.implicitHeight + 2 * inset
    color: S.surface; border.color: edge; radius: 14
    ColumnLayout {
        id: stack
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
        anchors.margins: root.inset
        spacing: root.gap
        ColumnLayout {
            visible: !!root.heading || !!root.description
            Layout.fillWidth: true; spacing: 5
            Copy { visible: !!root.heading; Layout.fillWidth: true; text: root.heading; size: 17; strong: true }
            Copy {
                visible: !!root.description
                Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub
                text: root.description; lineHeight: 1.22
            }
        }
    }
}
