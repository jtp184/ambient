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
        Layout.preferredHeight: root.results.length > 2 && root.item && root.item.saved.grade ? 180 : 202
        spacing: 22
        Item {
            Layout.fillWidth: true
            Layout.preferredWidth: 360
            Layout.fillHeight: true
            CalibrationPlot {
                anchors.centerIn: parent
                readonly property real aspect: root.item ? root.item.width / root.item.height : 1
                width: Math.min(parent.width, parent.height * aspect)
                height: width / aspect
                result: root.item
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
                text: root.preview ? "Check the camera framing and lighting. Keep both eyes in view as you turn." :
                      root.pointer && root.item.landed < root.item.pairs ?
                      "Some nearby targets were missed. Use the lens for small controls." :
                      root.pointer ? "Use the lens for extra precision on small controls." :
                      "Aim inside a window to focus it. Pointing requires the lens."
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
        }
    }
    Copy {
        Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13; color: S.amber
        visible: root.results.some(r => r.regression)
        text: "Saving will reduce control on " + root.results.filter(r => r.regression).map(r => r.name).join(", ") + ". You can keep your previous calibration."
    }
}
