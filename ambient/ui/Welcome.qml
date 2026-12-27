import QtQuick
import QtQuick.Layouts
import "Style.js" as S

Section {
    id: root
    property int step: 0
    signal done()
    readonly property var stages: [
        ["Welcome to Ambient", "camera",
         "Look to aim, then choose when to act. Start in Preview. Your camera and microphone stay off until you turn them on.",
         "To set up gaze, get the face model and start the camera below. Sit in your usual spot and check for two eye markers in the mirror."],
        ["Follow the filled dot", "Calibration",
         "Allow about 75 seconds per display. Keep looking at the dot as you gently turn or tilt your head. When two dots appear, move just your eyes.",
         "If a head movement stays amber, press Enter to use your pose and hold still. Space skips the remaining movements on this display. P pauses."],
        ["Check your aim in Preview", "point",
         "Review the five accuracy checks and nearby pairs on each display. Save the map, then try Practice pointing. Use the lens for displays graded Window.",
         "In Calibration → Actions, start practice. Choose Point, look at a target and press Enter when the ring turns mint. Look back and confirm with Enter."],
        ["Choose how to act", "Commands",
         "In Calibration, test a phrase, learn your whistle range and pauses, or record a pose with one or both hands. Assign actions in Commands.",
         "Choose Control when you’re ready for desktop actions. Esc cancels a request in Ambient. Stop all releases both inputs and returns to Preview."]
    ]
    edge: "#396353"; gap: 12
    RowLayout {
        Layout.fillWidth: true; spacing: 12
        Glyph { name: root.stages[root.step][1]; width: 26; color: S.accent }
        Copy { Layout.fillWidth: true; text: root.stages[root.step][0]; strong: true; size: 21 }
        Copy { text: (root.step + 1) + " of " + root.stages.length; color: S.sub }
    }
    RowLayout {
        Layout.fillWidth: true; spacing: 6
        Repeater {
            model: root.stages.length
            Rectangle { required property int index; Layout.fillWidth: true; height: 3; radius: 2; color: index <= root.step ? S.accent : S.line }
        }
    }
    Copy { Layout.fillWidth: true; text: root.stages[root.step][2]; size: 16; lineHeight: 1.28; wrapMode: Text.Wrap }
    ReticleKey { visible: root.step === 1 }
    Copy { Layout.fillWidth: true; text: root.stages[root.step][3]; color: S.sub; lineHeight: 1.24; wrapMode: Text.Wrap }
    RowLayout {
        Layout.fillWidth: true
        ActionButton {
            visible: root.step < root.stages.length - 1
            objectName: "skipTour"; text: "Skip tour"; quiet: true; small: true
            onClicked: root.done()
        }
        Item { Layout.fillWidth: true }
        ActionButton { visible: root.step > 0; text: "Back"; small: true; onClicked: --root.step }
        ActionButton {
            objectName: "nextTour"
            text: root.step === root.stages.length - 1 ? "Choose inputs" : "Next"; primary: true; small: true; glyph: "right"
            onClicked: if (root.step === root.stages.length - 1) root.done(); else ++root.step
        }
    }
}
