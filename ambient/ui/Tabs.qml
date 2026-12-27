import QtQuick
import QtQuick.Layouts
import "Style.js" as S

RowLayout {
    id: root
    property string prefix: "tab"
    property bool guided: false
    property var names
    property int index: 0
    signal choose(int selected)
    spacing: 6
    Repeater {
        model: root.names
        ActionButton {
            required property string modelData
            required property int index
            objectName: root.prefix + modelData
            text: modelData
            small: true; quiet: true
            selected: root.index === index
            tint: selected ? S.accent : S.sub
            Rectangle {
                objectName: "tour-" + parent.objectName
                visible: root.guided && parent.selected
                anchors.fill: parent; radius: 8
                color: "transparent"; border.color: S.accent
            }
            onClicked: root.choose(index)
        }
    }
    Item { Layout.fillWidth: true }
}
