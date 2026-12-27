import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "Style.js" as S

Popup {
    id: root
    default property alias body: stack.body
    required property string heading
    readonly property bool compact: Overlay.overlay && Overlay.overlay.height < 500
    modal: true; focus: true
    width: Math.min(456, Overlay.overlay.width - 50)
    padding: compact ? 16 : 24
    rightPadding: padding - 9
    onClosed: stack.contentY = 0
    anchors.centerIn: Overlay.overlay
    background: Rectangle { color: S.surface; border.color: S.line; radius: 16 }
    Overlay.modal: Rectangle { color: "#a804070a" }
    contentItem: PageScroll {
        id: stack
        implicitHeight: Math.min(contentHeight, root.Overlay.overlay.height - 2 * root.padding - 26)
        gap: root.compact ? 9 : 14
        Copy { Layout.fillWidth: true; wrapMode: Text.Wrap; size: 21; strong: true; text: root.heading }
    }
}
