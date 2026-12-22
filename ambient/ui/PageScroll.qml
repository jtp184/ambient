import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "Style.js" as S

Flickable {
    id: root
    default property alias body: stack.data
    clip: true
    contentHeight: stack.implicitHeight + 5
    contentWidth: width
    boundsBehavior: Flickable.StopAtBounds
    flickableDirection: Flickable.VerticalFlick
    ScrollBar.vertical: ScrollBar {
        policy: root.contentHeight > root.height ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff; visible: root.contentHeight > root.height
        contentItem: Rectangle { implicitWidth: 5; radius: 3; color: S.line }
    }
    ColumnLayout {
        id: stack
        width: root.width - (root.contentHeight > root.height ? 13 : 0)
        spacing: 16
    }
}
