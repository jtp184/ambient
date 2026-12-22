import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import "Style.js" as S

ColumnLayout {
    id: root
    required property var results
    property string preferredDisplay: ""
    readonly property int selected: {
        const chosen = results.findIndex(r => r.name === preferredDisplay)
        if (chosen >= 0) return chosen
        const failed = results.findIndex(r => r.regression || r.grade === "Preview")
        if (failed >= 0) return failed
        return results.reduce((best,r,i) => r.width * r.height > results[best].width * results[best].height ? i : best, 0)
    }
    readonly property var item: results[selected] || results[0]
    readonly property bool pointer: !!item && item.grade === "Pointer"
    readonly property bool preview: !!item && item.grade === "Preview"
    Layout.fillWidth: true
    spacing: 15
    onResultsChanged: if (!results.length) preferredDisplay = ""

    RowLayout {
        Layout.fillWidth: true
        Layout.preferredHeight: 202
        spacing: 22
        Item {
            id: container
            Layout.fillWidth: true
            Layout.preferredWidth: 360
            Layout.fillHeight: true
            Rectangle {
                id: map
                anchors.centerIn: parent
                readonly property real aspect: root.item ? root.item.width / root.item.height : 1
                width: Math.min(parent.width, parent.height * aspect)
                height: width / aspect
                radius: 9; color: "#10171a"; border.color: "#35454a"
                Repeater {
                    model: 3
                    Item {
                        required property int index
                        anchors.fill: parent
                        Rectangle { x: parent.width * (index+1)/4; y: 6; width: 1; height: parent.height - 12; color: "#1e2a2e" }
                        Rectangle { y: parent.height * (index+1)/4; x: 6; height: 1; width: parent.width - 12; color: "#1e2a2e" }
                    }
                }
                Repeater {
                    model: root.item ? root.item.targets : []
                    delegate: Item {
                        id: check
                        required property var modelData
                        readonly property real dx: Math.max(0,Math.min(1,modelData.x)) * map.width - x
                        readonly property real dy: Math.max(0,Math.min(1,modelData.y)) * map.height - y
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
                            x: -9; y: -9; width: 18; height: 18; radius: 9
                            color: "transparent"; border.color: S.sub; border.width: 1.5
                        }
                        Rectangle {
                            x: check.dx-5; y: check.dy-5; width: 10; height: 10; radius: 5
                            color: check.ink; border.color: S.ink; border.width: 1
                            HoverHandler { id: hover }
                            ToolTip.visible: hover.hovered
                            ToolTip.text: check.modelData.error + " px error"
                        }
                    }
                }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true
            Layout.preferredWidth: 300
            spacing: 10
            Picker {
                objectName: "reviewDisplay"
                visible: root.results.length > 1
                model: root.results.map(r => r.name)
                currentIndex: root.item ? model.indexOf(root.item.name) : -1
                onActivated: i => root.preferredDisplay = root.results[i].name
                Accessible.name: "Inspect display"
            }
            Copy {
                Layout.fillWidth: true; size: 17; strong: true
                wrapMode: Text.Wrap
                text: root.preview ? "Keep this display in Preview" : root.pointer ? "Ready for pointing" : "Ready for window control"
                color: root.preview ? S.amber : S.accent
            }
            Copy {
                Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub; lineHeight: 1.2
                text: root.preview ? "Try a detailed pass with even light. Keep both eyes in view as you turn." :
                      root.pointer ? "You can move the pointer directly. Use the lens to aim at small controls." :
                      "Aim inside a window to focus it. Open the precision lens before moving the pointer."
            }
            RowLayout {
                spacing: 7
                Rectangle { width: 13; height: 13; radius: 7; color: "transparent"; border.color: S.sub }
                Copy { text: "Target"; size: 12; color: S.sub }
                Rectangle { Layout.leftMargin: 7; width: 9; height: 9; radius: 5; color: S.accent }
                Copy { text: "Estimate"; size: 12; color: S.sub }
                Rectangle { visible: root.preview; Layout.leftMargin: 7; width: 9; height: 9; radius: 5; color: S.amber }
                Copy { visible: root.preview; text: "Miss"; size: 12; color: S.sub }
            }
            Copy {
                visible: !!root.item && root.item.previous >= 0
                Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.dim; size: 13
                text: root.item ? "Saved median   " + root.item.previous + " px     ·     New   " + root.item.median + " px" : ""
            }
        }
    }
    Copy {
        Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13; color: S.amber
        visible: root.results.some(r => r.regression)
        text: "Saving will reduce control on " + root.results.filter(r => r.regression).map(r => r.name).join(", ") + ". You can keep your previous calibration."
    }
}
