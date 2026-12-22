import QtQuick
import QtQuick.Controls.Basic
import "Style.js" as S

ComboBox {
    id: root
    implicitWidth: 195
    implicitHeight: 40
    hoverEnabled: true
    leftPadding: 13; rightPadding: 34
    opacity: enabled ? 1 : 0.5
    background: Rectangle {
        color: root.hovered || root.down ? S.hover : S.raised
        border.width: 1; border.color: root.visualFocus ? S.accent : S.line
        radius: 9
    }
    contentItem: Copy { text: root.displayText; size: 14; strong: true }
    indicator: Glyph {
        name: "down"; color: S.dim
        width: 16; x: parent.width - width - 11
        anchors.verticalCenter: parent.verticalCenter
    }
    delegate: ItemDelegate {
        id: row
        required property int index
        width: root.popup.width - 10; height: 36
        highlighted: root.highlightedIndex === index
        background: Rectangle { color: row.highlighted ? S.hover : "transparent"; radius: 6 }
        contentItem: Copy { text: root.textAt(row.index); color: row.index === root.currentIndex ? S.accent : S.text }
    }
    popup: Popup {
        y: root.height + 5
        width: root.width
        implicitHeight: Math.min(menu.contentHeight + 10, 280)
        topMargin: 8; bottomMargin: 8
        padding: 5
        contentItem: ListView {
            id: menu
            clip: true
            model: root.popup.visible ? root.delegateModel : null
            currentIndex: root.highlightedIndex
            ScrollIndicator.vertical: ScrollIndicator {}
        }
        background: Rectangle { color: S.raised; radius: 10; border.color: S.line }
    }
    HoverHandler { cursorShape: Qt.PointingHandCursor }
}
