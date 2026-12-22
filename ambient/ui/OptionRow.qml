import QtQuick
import QtQuick.Layouts
import "Style.js" as S

RowLayout {
    id: root
    property string title: ""
    property string detail: ""
    property string glyph: ""
    Layout.fillWidth: true
    spacing: 16
    Glyph {
        visible: !!root.glyph
        name: root.glyph; color: S.accent; width: 20
    }
    ColumnLayout {
        Layout.fillWidth: true; spacing: 4
        Copy { Layout.fillWidth: true; text: root.title; strong: true; wrapMode: Text.Wrap }
        Copy {
            visible: !!root.detail
            Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.dim; size: 13
            text: root.detail; lineHeight: 1.2
        }
    }
}
