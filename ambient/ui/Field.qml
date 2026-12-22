import QtQuick
import QtQuick.Controls.Basic
import "Style.js" as S

TextField {
    id: root
    implicitHeight: 40
    leftPadding: 12; rightPadding: 12
    color: S.text; placeholderTextColor: S.dim
    font.family: S.font
    font.pixelSize: 14
    selectionColor: S.accent; selectedTextColor: S.ink
    background: Rectangle {
        radius: 9; color: S.base
        border.color: root.activeFocus ? S.accent : S.line
    }
}
