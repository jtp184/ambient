import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "Style.js" as S

Flickable {
    id: root
    // Give layouts a nonzero size hint even when opening a hidden tab first.
    implicitWidth: 1; implicitHeight: 1
    default property alias body: stack.data
    clip: true
    contentHeight: stack.implicitHeight + 5
    contentWidth: width
    boundsBehavior: Flickable.StopAtBounds
    flickableDirection: Flickable.VerticalFlick
    function revealFocus() {
        if (!visible || !Window.window || contentHeight <= height) return
        const item = Window.window.activeFocusItem
        if (!item || !item.visualFocus) return
        let ancestor = item.parent
        while (ancestor && ancestor !== stack) ancestor = ancestor.parent
        if (!ancestor) return
        const y = item.mapToItem(root, 0, 0).y
        const pad = Math.min(36, (height - item.height) / 2)
        if (y < pad) contentY = Math.max(0, contentY + y - pad)
        else if (y + item.height > height - pad)
            contentY = Math.min(contentHeight - height, contentY + y + item.height - height + pad)
    }
    Connections {
        target: root.Window.window
        enabled: root.visible
        function onActiveFocusItemChanged() { Qt.callLater(root.revealFocus) }
    }
    ScrollBar.vertical: ScrollBar {
        policy: root.contentHeight > root.height ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff; visible: root.contentHeight > root.height
        contentItem: Rectangle { implicitWidth: 5; radius: 3; color: S.line }
    }
    ColumnLayout {
        id: stack
        // Reserve the gutter even when the scrollbar hides. A camera preview
        // sizes its height from this width, so toggling the gutter can oscillate.
        width: Math.max(0, root.width - 13)
        spacing: 16
    }
}
