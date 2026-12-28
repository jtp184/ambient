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
    property string selected: ""
    readonly property var pose: settings.poses.find(p => p.id === selected) || settings.poses[0]
    onLatestChanged: if (latest) { selected = latest; library.reset() }
    onProfileChanged: {
        selected = ""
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
            text: "Record pose"; glyph: "plus"; small: true; primary: true
            objectName: "addPose"; guided: root.shell.tourTarget === objectName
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
            onToggleEntry: (key, on) => desk.hands.enable(key, on)
        }
        PageScroll {
            id: editor
            Layout.fillWidth: true; Layout.preferredWidth: 444; Layout.minimumWidth: 280
            Layout.fillHeight: true; Layout.minimumHeight: 0
            Section {
                inset: root.compact ? 13 : 18; gap: 10
                OptionRow {
                    title: root.pose.name
                    detail: root.pose.side === "both" ? root.pose.group : ""
                    Copy {
                        visible: !root.pose.enabled && root.pose.action !== "ignore"
                        text: "Off"; color: S.amber
                    }
                }
                Picker {
                    visible: root.pose.side !== "both"
                    objectName: "gestureSide"
                    Accessible.name: "Hand for " + root.pose.name
                    Layout.fillWidth: true
                    readonly property var sides: ["either", "left", "right"]
                    model: root.settings.groups.slice(0, 3)
                    currentIndex: sides.indexOf(root.pose.side)
                    onActivated: i => desk.hands.setSide(root.pose.id, sides[i])
                }
                Copy { text: "Action"; color: S.sub; size: 13 }
                HandAction {
                    objectName: "gesture-" + root.pose.id
                    Accessible.name: root.pose.name + " action"
                    Layout.fillWidth: true
                    actions: root.settings.actions
                    currentIndex: actions.findIndex(c => c.id === root.pose.action)
                    onActivated: i => desk.hands.bind(root.pose.id, actions[i].id)
                }
                Copy {
                    visible: root.pose.action === "confirm"
                    Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub; size: 13
                    text: "After the prompt, lower both hands, look at the target and hold this pose."
                }
                ActionButton {
                    visible: root.pose.changed || root.pose.removable
                    objectName: "resetPose"
                    small: true; quiet: true; danger: root.pose.removable
                    text: root.pose.removable ? "Remove pose" : "Reset pose"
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
                    text: "Lower both hands between gestures."
                }
            }
        }
    }
}
