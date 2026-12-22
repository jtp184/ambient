import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "Style.js" as S

Popup {
    id: root
    default property alias body: stack.data
    required property string heading
    modal: true; focus: true
    width: Math.min(456, Overlay.overlay.width - 50)
    padding: 26
    anchors.centerIn: Overlay.overlay
    background: Rectangle { color: S.surface; border.color: S.line; radius: 16 }
    Overlay.modal: Rectangle { color: "#a804070a" }
    contentItem: ColumnLayout {
        id: stack
        spacing: 14
        Copy { size: 21; strong: true; text: root.heading }
    }
}
