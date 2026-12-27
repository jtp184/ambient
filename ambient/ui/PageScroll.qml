import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "Style.js" as S

Flickable {
    id: root
    // Give layouts a nonzero size hint even when opening a hidden tab first.
    implicitWidth: 1; implicitHeight: 1
    default property alias body: stack.data
    property int gap: 16
    clip: true
    contentHeight: stack.implicitHeight + 5
    contentWidth: width
    boundsBehavior: Flickable.StopAtBounds
    flickableDirection: Flickable.VerticalFlick
    function keyboardFocus(item) {
        // TextField and TextArea expose focusReason instead of visualFocus.
        return item && (item.visualFocus || item.focusReason === Qt.TabFocusReason ||
            item.focusReason === Qt.BacktabFocusReason || item.focusReason === Qt.ShortcutFocusReason)
    }
    function revealFocus() {
        if (!visible || !Window.window || contentHeight <= height) return
        const item = Window.window.activeFocusItem
        if (!keyboardFocus(item)) return
        // A multiline snippet can be taller than the entire page. Reveal its
        // scrollable viewport and let the editor keep the caret in view.
        let target = item
        let ancestor = item.parent
        while (ancestor && ancestor !== stack) {
            if (ancestor.clip && ancestor.height < target.height) target = ancestor
            ancestor = ancestor.parent
        }
        if (!ancestor) return
        const y = target.mapToItem(root, 0, 0).y
        const pad = Math.max(0, Math.min(36, (height - target.height) / 2))
        if (y < pad) contentY = Math.max(0, contentY + y - pad)
        else if (y + target.height > height - pad)
            contentY = Math.min(contentHeight - height, contentY + y + target.height - height + pad)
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
        spacing: root.gap
    }
}
