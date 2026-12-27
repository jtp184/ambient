import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import "Style.js" as S

OptionRow {
    id: root
    required property real low
    required property real high
    required property real step
    required property real current
    required property string key
    property string suffix: " ms"
    property int trackWidth: 188
    Slider {
        id: control
        objectName: root.key
        Accessible.name: root.title
        Layout.preferredWidth: root.trackWidth
        from: root.low; to: root.high
        stepSize: root.step; value: root.current
        snapMode: Slider.SnapAlways
        onPressedChanged: if (!pressed && value !== root.current) desk.edit(root.key, Math.round(value))
        onMoved: if (!pressed) desk.edit(root.key, Math.round(value))
        background: Rectangle {
            x: control.leftPadding; y: control.topPadding + control.availableHeight/2 - height/2
            width: control.availableWidth; height: 4; radius: 2
            color: S.line
            Rectangle { width: control.visualPosition * parent.width; height: 4; radius: 2; color: S.accent }
        }
        handle: Rectangle {
            width: 16; height: 16; radius: 8
            x: control.leftPadding + control.visualPosition * (control.availableWidth - width)
            y: control.topPadding + control.availableHeight/2 - height/2
            color: control.pressed || control.visualFocus ? S.text : S.accent
        }
    }
    Copy {
        Layout.preferredWidth: 74
        text: Math.round(control.value) + root.suffix
        horizontalAlignment: Text.AlignRight; color: S.sub; size: 13
    }
}
