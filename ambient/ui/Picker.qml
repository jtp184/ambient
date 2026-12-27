import QtQuick
import QtQuick.Controls.Basic
import "Style.js" as S

ComboBox {
    id: root
    // Section labels are decorations, never keyboard-selectable values.
    property var sections: []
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
        readonly property string section: root.sections[index] || ""
        readonly property bool header: !!section && (!index || root.sections[index - 1] !== section)
        width: root.popup.width - 10; height: header ? 64 : 36
        containmentMask: QtObject {
            function contains(point: point): bool {
                return point.y >= (row.header ? 28 : 0) && point.y < row.height && point.x >= 0 && point.x < row.width
            }
        }
        topPadding: header ? 34 : 6
        highlighted: root.highlightedIndex === index
        background: Rectangle {
            color: row.highlighted ? S.hover : "transparent"; radius: 6
            Rectangle {
                visible: row.header; width: parent.width; height: 28; color: S.raised
                Copy {
                    anchors.left: parent.left; anchors.leftMargin: 6; anchors.verticalCenter: parent.verticalCenter
                    text: row.section.toUpperCase(); color: S.accent; size: 11; strong: true; font.letterSpacing: 1
                }
            }
        }
        contentItem: Copy { text: root.textAt(row.index); color: row.index === root.currentIndex ? S.accent : S.text }
    }
    popup: Popup {
        y: root.height + 5
        width: root.width
        implicitHeight: Math.min(menu.contentHeight + 10, root.sections.length && Overlay.overlay ?
                                 Math.min(406, Overlay.overlay.height * 0.56) : 280)
        topMargin: 8; bottomMargin: 8
        padding: 5
        contentItem: ListView {
            id: menu
            clip: true
            model: root.popup.visible ? root.delegateModel : null
            currentIndex: root.highlightedIndex
            ScrollBar.vertical: ScrollBar {
                policy: menu.contentHeight > menu.height ? ScrollBar.AsNeeded : ScrollBar.AlwaysOff
                active: root.popup.visible
            }
        }
        background: Rectangle { color: S.raised; radius: 10; border.color: S.line }
    }
    HoverHandler { cursorShape: Qt.PointingHandCursor }
}
