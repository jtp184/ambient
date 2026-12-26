import QtQuick
import QtQuick.Layouts
import "Style.js" as S

Section {
    id: root
    property int step: 0
    signal done()
    readonly property var stages: [
        ["Welcome to Ambient", "eye",
         "Look to aim. Use a key, a phrase, a whistle or a hand pose to act. Start in Preview to see each target without moving the pointer.",
         "The camera measures gaze. You can try voice and whistles with just a microphone."],
        ["Choose your inputs", "camera",
         "For desktop commands, get the gaze model and start your camera. Sit as you normally work and check that both eyes are marked in the mirror.",
         "Voice and hands have separate models. Whistles work with your microphone alone for practice."],
        ["Calibrate and practice", "Calibration",
         "On Gaze, follow the filled dot. Move your head only when prompted. Save your results and try Practice pointing. A bold mint ring means the target has settled.",
         "Use the other Calibration tabs to test a phrase, match a whistle or capture a hand pose. Set actions in Commands."],
        ["Try your first command", "point",
         "In Calibration → Actions, start practice. Choose Point, look at a target and press Enter. Press Enter again to confirm in Preview. For a Window result, use Lens and press G inside it.",
         "Choose Control to send actions. Esc cancels a request in Ambient. Stop all releases the camera and microphone."]
    ]
    edge: "#396353"; gap: 17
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
    Copy { Layout.fillWidth: true; text: root.stages[root.step][3]; color: S.sub; lineHeight: 1.24; wrapMode: Text.Wrap }
    RowLayout {
        Layout.fillWidth: true
        ActionButton {
            visible: root.step < 3
            objectName: "skipTour"; text: "Skip tour"; quiet: true; small: true
            onClicked: root.done()
        }
        Item { Layout.fillWidth: true }
        ActionButton { visible: root.step > 0; text: "Back"; small: true; onClicked: --root.step }
        ActionButton {
            objectName: "nextTour"
            text: root.step === 3 ? "Choose inputs" : "Next"; primary: true; small: true; glyph: "right"
            onClicked: if (root.step === 3) root.done(); else ++root.step
        }
    }
}
