import QtQuick
import QtQuick.Layouts

RowLayout {
    Layout.fillWidth: true
    spacing: 8
    Repeater {
        model: [["aim", "Adjust"], ["hold", "Hold still"], ["lost", "Tracking lost"]]
        RowLayout {
            required property var modelData
            spacing: 8
            Layout.fillWidth: true
            CalibrationReticle {
                id: icon
                width: 32; status: parent.modelData[0]; progress: holding ? 0.72 : 0
            }
            Copy { text: parent.modelData[1]; color: icon.tint; strong: true; size: 13 }
        }
    }
}
