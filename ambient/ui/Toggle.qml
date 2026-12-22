import QtQuick
import QtQuick.Controls.Basic
import "Style.js" as S

Switch {
    id: root
    implicitWidth: 42
    implicitHeight: 32
    opacity: enabled ? 1 : 0.45
    padding: 0
    hoverEnabled: true
    indicator: Rectangle {
        anchors.centerIn: parent
        width: 40; height: 23
        radius: 12
        color: root.checked ? S.accent : root.hovered ? "#54616a" : "#3b4752"
        border.color: root.visualFocus ? S.text : "transparent"
        Rectangle {
            y: 3
            width: 17; height: 17; radius: 9
            x: root.checked ? 20 : 3
            color: root.checked ? S.ink : "#d5dde0"
            Behavior on x { NumberAnimation { duration: 120 } }
        }
    }
    contentItem: Item {}
    HoverHandler { cursorShape: Qt.PointingHandCursor }
}
