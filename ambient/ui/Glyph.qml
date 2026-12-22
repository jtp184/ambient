import QtQuick
import "Style.js" as S

Item {
    id: root
    property string name
    property color color: S.sub
    property real weight: 1.75
    implicitWidth: 20
    implicitHeight: width
    Image {
        anchors.fill: parent
        sourceSize: Qt.size(56,56)
        source: !S.icons[root.name] ? "" : "data:image/svg+xml;utf8," + encodeURIComponent(
            '<svg xmlns="http://www.w3.org/2000/svg" width="24" height="24" viewBox="0 0 24 24">'
            + '<path d="' + S.icons[root.name] + '" stroke="' + root.color + '" stroke-width="' + root.weight
            + '" stroke-linecap="round" stroke-linejoin="round" fill="none"/></svg>')
    }
}
