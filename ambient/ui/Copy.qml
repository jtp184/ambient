import QtQuick
import "Style.js" as S

Text {
    property int size: 14
    property bool strong: false
    font.family: S.font
    font.pixelSize: size
    font.weight: strong ? Font.DemiBold : Font.Normal
    color: S.text
    textFormat: Text.PlainText
    verticalAlignment: Text.AlignVCenter
    elide: Text.ElideRight
    lineHeight: 1.12
}
