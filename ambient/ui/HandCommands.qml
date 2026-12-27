import QtQuick
import QtQuick.Layouts
import "Style.js" as S

ColumnLayout {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var settings: prefs.hand
    readonly property string profile: prefs.profile
    readonly property string latest: settings.latest
    readonly property bool available: prefs.models.hands === "ready"
    readonly property bool configured: available && prefs.gestures && prefs.level >= 3
    readonly property bool compact: root.width < 680
    property string selected: "Closed_Fist"
    readonly property var pose: settings.poses.find(p => p.id === selected) || settings.poses[1]
    onLatestChanged: if (latest) { selected = latest; library.reset() }
    onProfileChanged: {
        selected = "Closed_Fist"
        if (library) library.reset()
    }
    spacing: 12
    RowLayout {
        Layout.fillWidth: true; spacing: 10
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
        Copy {
            Layout.fillWidth: true; strong: true; wrapMode: Text.Wrap
            text: !root.available ? "Hand model needed for tracking" : root.configured ?
                "Hand tracking on" : "Hand tracking off"
        }
        ActionButton {
            text: "Test or add a pose"; glyph: "plus"; small: true; primary: true
            objectName: "addPose"
            onClicked: root.shell.calibrate(3)
        }
    }
    RowLayout {
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0
        spacing: root.compact ? 10 : 16
        CommandLibrary {
            id: library
            entries: root.settings.poses
            groups: root.settings.groups
            gestures: true
            selected: root.pose.id
            onChoose: entry => { root.selected = entry.id; editor.contentY = 0 }
        }
        PageScroll {
            id: editor
            Layout.fillWidth: true; Layout.preferredWidth: 444; Layout.minimumWidth: 280
            Layout.fillHeight: true; Layout.minimumHeight: 0
            Section {
                inset: root.compact ? 13 : 18; gap: 10
                OptionRow {
                    title: root.pose.name
                    detail: root.pose.group + "  ·  " + (root.pose.custom ? "Custom" : "Built-in")
                    Glyph { visible: root.pose.locked; width: 18; name: "lock"; color: S.dim }
                }
                Copy {
                    Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub; size: 13
                    text: root.pose.locked ? "Spread all five fingers on either hand to cancel immediately." :
                        !root.pose.custom ? "Curl all four fingers in and fold your thumb over them." :
                        root.pose.group === "Both hands" ? "Hold both shapes at the same time, with each hand in view." :
                        "Hold the finger positions you recorded."
                }
                Copy { text: "Action"; color: S.sub; size: 13 }
                HandAction {
                    objectName: "gesture-" + root.pose.id
                    Accessible.name: root.pose.name + " action"
                    enabled: !root.pose.locked
                    Layout.fillWidth: true
                    actions: root.settings.actions
                    currentIndex: actions.findIndex(c => c.id === root.pose.action)
                    onActivated: i => desk.hands.bind(root.pose.id, actions[i].id)
                }
                Copy {
                    visible: root.pose.action === "confirm"
                    Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub; size: 13
                    text: "After the prompt, lower both hands, look at the target and hold this pose. Some actions require keyboard confirmation."
                }
                ActionButton {
                    visible: root.pose.changed || root.pose.removable
                    objectName: "resetPose"
                    small: true; quiet: true; danger: root.pose.removable
                    text: root.pose.removable ? "Remove gesture" : "Reset action"
                    glyph: root.pose.removable ? "close" : "undo"
                    onClicked: if (root.pose.removable) remove.open(); else desk.hands.bind(root.pose.id, "")
                }
                Prompt {
                    id: remove
                    heading: "Remove gesture?"
                    Copy {
                        Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub
                        text: "This deletes the recorded pose and action for “" + root.pose.name + "” from this profile."
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        Item { Layout.fillWidth: true }
                        ActionButton { text: "Keep"; small: true; onClicked: remove.close() }
                        ActionButton {
                            objectName: "removePose"
                            text: "Remove"; small: true; danger: true
                            onClicked: { remove.close(); desk.hands.bind(root.pose.id, "") }
                        }
                    }
                }
            }
            Section {
                inset: root.compact ? 13 : 18; gap: 8
                ScaleRow {
                    title: "Hold time"; key: "hands.hold_ms"
                    trackWidth: root.compact ? 88 : 170
                    low: 300; high: 1500; step: 100; current: root.settings.hold
                }
                Copy {
                    Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub; size: 13
                    text: "Applies to all gestures except open palm. Lower both hands between gestures. Desktop actions ask for confirmation."
                }
            }
        }
    }
}
