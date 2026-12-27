import QtQuick
import "Style.js" as S

Item {
    id: root
    required property string pattern
    property color tint: S.accent
    readonly property bool continuous: ["rise", "fall", "arch", "dip"].includes(pattern)
    property int heard: notes.length
    readonly property var notes: {
        let keys = [0]
        if (pattern && !continuous) {
            for (const step of pattern.split("-"))
                keys.push(keys[keys.length-1] + (step === "up" ? 1 : step === "down" ? -1 : 0))
        }
        return keys
    }
    readonly property real stepWidth: (width - 12) / Math.max(1, notes.length - 1)
    readonly property real spread: Math.max(...notes) - Math.min(...notes)
    readonly property real start: height/2 + (Math.max(...notes) + Math.min(...notes)) / 2 * unit
    readonly property real unit: (height - 10) / Math.max(1,spread)
    implicitWidth: 84
    implicitHeight: 32
    WhistleCue {
        anchors.fill: parent
        visible: root.continuous
        pattern: root.pattern; tint: root.tint
    }
    Repeater {
        model: root.continuous ? [] : root.notes
        Item {
            required property real modelData
            required property int index
            x: root.notes.length === 1 ? root.width/2 : 6 + root.stepWidth*index
            y: root.start - modelData * root.unit
            Rectangle {
                visible: index+1 < root.notes.length
                readonly property real delta: (modelData - (root.notes[index+1] || 0)) * root.unit
                y: -1; width: Math.sqrt(root.stepWidth**2 + delta**2); height: 2
                color: index + 1 < root.heard ? Qt.alpha(root.tint, 0.57) : "#445460"; radius: 1
                transformOrigin: Item.Left
                rotation: Math.atan2(delta, root.stepWidth)*180/Math.PI
            }
            Rectangle {
                x: -4; y: -4; width: 8; height: 8; radius: 4
                color: index === 0 || index >= root.heard ? S.surface : root.tint
                border.color: index < root.heard ? root.tint : index === root.heard ? S.text : "#637482"
                border.width: 2
            }
        }
    }
}
