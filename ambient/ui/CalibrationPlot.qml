import QtQuick
import QtQuick.Controls.Basic
import "Style.js" as S

Rectangle {
    id: map
    required property var result
    readonly property var targets: result ? result.targets : []
    readonly property real diameter: Math.max(5, Math.min(18, width * 0.095, height * 0.14))
    radius: 7; color: "#10191c"; border.color: "#35454a"
    clip: true
    Repeater {
        model: 3
        Item {
            required property int index
            anchors.fill: parent
            Rectangle { x: parent.width * (index+1)/4; y: 4; width: 1; height: parent.height - 8; color: "#203136" }
            Rectangle { y: parent.height * (index+1)/4; x: 4; height: 1; width: parent.width - 8; color: "#203136" }
        }
    }
    Repeater {
        model: map.targets
        delegate: Item {
            id: check
            required property var modelData
            readonly property real pad: map.diameter / 3
            readonly property real dx: Math.max(pad, Math.min(map.width-pad, modelData.x * map.width)) - x
            readonly property real dy: Math.max(pad, Math.min(map.height-pad, modelData.y * map.height)) - y
            readonly property color ink: modelData.hit ? S.accent : S.amber
            x: modelData.u * map.width
            y: modelData.v * map.height
            Rectangle {
                width: Math.hypot(check.dx, check.dy)
                height: 2; y: -1; color: check.ink; opacity: 0.65
                transformOrigin: Item.Left
                rotation: Math.atan2(check.dy,check.dx) * 180 / Math.PI
            }
            Rectangle {
                x: -width/2; y: -width/2; width: map.diameter; height: width; radius: width/2
                color: "transparent"; border.color: S.sub; border.width: width < 12 ? 1 : 1.5
            }
            Rectangle {
                x: check.dx-width/2; y: check.dy-width/2
                width: Math.max(4, map.diameter * 0.56); height: width; radius: width/2
                color: check.ink; border.color: S.ink; border.width: 1
                HoverHandler { id: hover }
                ToolTip.visible: hover.hovered
                ToolTip.text: check.modelData.error + " px error"
            }
        }
    }
    // Legacy maps have counts but no per-target coordinates.
    Column {
        visible: !!map.result && !map.targets.length
        anchors.centerIn: parent
        spacing: 5
        Copy {
            visible: map.height >= 50 && map.width >= 68
            anchors.horizontalCenter: parent.horizontalCenter
            text: map.result ? map.result.hits + "/" + map.result.total + " hits" : ""
            strong: true; size: 13
        }
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            spacing: 2
            Repeater {
                model: map.result && !map.targets.length ? Math.min(20, map.result.total) : 0
                Rectangle {
                    required property int index
                    width: Math.max(2, Math.min(16, map.width / map.result.total - 4))
                    height: 5; radius: 2
                    color: index < map.result.hits ? S.accent : S.amber
                }
            }
        }
    }
}
