import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "Style.js" as S

Button {
    id: root
    property string glyph: ""
    property bool primary: false
    property bool quiet: false
    property bool danger: false
    property bool guided: false
    property bool small: false
    property bool selected: false
    property string help: ""
    property color tint: danger ? S.red : primary ? S.ink : selected ? S.accent : S.text
    implicitWidth: contentItem.implicitWidth + (text ? (small ? 24 : 34) : 18)
    implicitHeight: small ? 35 : 44
    leftPadding: 8; rightPadding: 8
    opacity: enabled ? 1 : 0.45
    hoverEnabled: true
    focusPolicy: Qt.StrongFocus
    Rectangle {
        objectName: "cue-" + root.objectName
        visible: root.guided && root.enabled
        anchors.fill: parent; anchors.margins: -4
        color: "transparent"; radius: root.small ? 11 : 13
        border.width: 2; border.color: S.accent
    }
    Accessible.name: text || help
    ToolTip.visible: hovered && help.length > 0
    ToolTip.text: help
    ToolTip.delay: 600
    background: Rectangle {
        radius: root.small ? 8 : 10
        color: root.primary ? (root.down ? "#77d9b0" : root.hovered ? "#b1ffdf" : S.accent)
                : root.selected ? S.wash : root.down ? S.line : root.hovered ? S.hover
                : root.quiet ? "transparent" : S.raised
        border.width: root.visualFocus ? 2 : root.primary || root.quiet || root.selected ? 0 : 1
        border.color: root.visualFocus ? (root.primary ? S.text : S.accent) : S.line
        Behavior on color { ColorAnimation { duration: 110 } }
    }
    contentItem: Item {
        implicitWidth: content.implicitWidth
        RowLayout {
            id: content
            anchors.centerIn: parent
            spacing: 8
            Glyph {
                visible: root.glyph !== ""
                name: root.glyph; color: root.tint
                width: root.small ? 16 : 19
            }
            Copy {
                visible: root.text !== ""
                text: root.text; size: root.small ? 13 : 14; strong: true
                color: root.tint
            }
        }
    }
    HoverHandler { cursorShape: Qt.PointingHandCursor }
}
