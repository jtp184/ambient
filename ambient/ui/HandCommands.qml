import QtQuick
import QtQuick.Layouts
import "Style.js" as S

PageScroll {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var settings: prefs.hand
    readonly property var instructions: ({
        Open_Palm: "Spread all five fingers. Cancels immediately.",
        Thumb_Up: "Make a fist and raise your thumb.",
        Thumb_Down: "Make a fist with your thumb pointing down.",
        Closed_Fist: "Curl all four fingers in and fold your thumb over them.",
        Victory: "Make a V with your index and middle fingers.",
        Pointing_Up: "Extend only your index finger.",
        ILoveYou: "Extend your thumb, index finger and little finger."
    })
    readonly property bool available: prefs.models.hands === "ready"
    readonly property bool configured: available && prefs.gestures && prefs.level >= 3
    Section {
        OptionRow {
            title: "Hand tracking"
            detail: !root.available ? "Get the hand model in Setup to use gestures." :
                "Hold a pose until it registers, then lower your hand to repeat. Desktop actions ask for confirmation."
            ActionButton {
                text: root.available ? "Test or add a pose" : "Set up hands"; small: true
                objectName: "addPose"
                onClicked: if (root.available) root.shell.calibrate(3); else root.shell.go("Setup")
            }
            Toggle {
                visible: root.available
                objectName: "handGestures"; Accessible.name: "Hand tracking"
                checked: root.configured
                enabled: !root.prefs.changingHands
                onToggled: {
                    if (checked && root.prefs.level < 3) desk.edit("level", 3)
                    desk.edit("controls.gestures", checked)
                }
            }
        }
        ScaleRow {
            title: "Hold time"; key: "hands.hold_ms"
            low: 300; high: 1500; step: 100; current: root.settings.hold
        }
    }
    Section {
        heading: "Gesture actions"
        description: "To confirm, lower your hand after the prompt, look back at the target and hold your confirmation pose."
        Repeater {
            model: root.settings.poses
            OptionRow {
                id: row
                required property var modelData
                title: modelData.name
                detail: root.instructions[modelData.id] || "Custom pose"
                ActionButton {
                    visible: row.modelData.removable; glyph: "close"; quiet: true; small: true; help: "Remove gesture"
                    onClicked: desk.hands.bind(row.modelData.id, "")
                }
                Picker {
                    objectName: "gesture-" + row.modelData.id
                    Accessible.name: row.modelData.name
                    enabled: row.modelData.id !== "Open_Palm"
                    model: root.settings.actions.map(c => c.name)
                    currentIndex: root.settings.actions.findIndex(c => c.id === row.modelData.action)
                    onActivated: i => desk.hands.bind(row.modelData.id, root.settings.actions[i].id)
                }
            }
        }
    }
}
