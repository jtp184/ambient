import QtQuick
import QtQuick.Layouts
import "Style.js" as S

ColumnLayout {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property int tab: shell.commandIndex
    function loadTune(tune) { whistlePage.loadTune(tune) }
    spacing: 16
    Tabs { names: ["Keyboard", "Voice", "Whistles", "Hands"]; index: root.tab; onChoose: i => root.shell.commandIndex = i }
    PageScroll {
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.minimumHeight: 0
        onVisibleChanged: contentY = 0
        visible: root.tab === 0
        Section {
            gap: 13
            OptionRow {
                title: "Desktop shortcuts"
                detail: !root.prefs.keysAvailable ? "Global shortcuts require X11." : "Active while the camera is on."
                ActionButton { text: "Test keys"; small: true; onClicked: root.shell.calibrate(4) }
                Toggle {
                    Accessible.name: "Desktop shortcuts"
                    checked: root.prefs.options.shortcuts
                    onToggled: desk.edit("desktop.shortcuts", checked)
                }
            }
            OptionRow {
                visible: root.prefs.options.shortcuts
                title: "Modifier keys"
                Picker {
                    objectName: "keyModifiers"; Accessible.name: "Modifier keys"
                    model: root.prefs.modifiers
                    currentIndex: model.indexOf(root.prefs.options.modifiers)
                    onActivated: index => desk.edit("desktop.modifiers", model[index])
                }
            }
        }
        Section {
            gap: 12
            Repeater {
                model: S.hotkeys
                ColumnLayout {
                    required property int index
                    required property var modelData
                    readonly property string action: modelData[0]
                    Layout.fillWidth: true; spacing: 11
                    Rectangle { visible: index > 0; Layout.fillWidth: true; height: 1; color: S.divider }
                    OptionRow {
                        title: modelData[1]
                        detail: root.prefs.conflicts.includes(action) ? "Shortcut taken. Change the modifier keys or use this command." : modelData[2]
                        glyph: modelData[3]
                        Row {
                            spacing: 5
                            Repeater {
                                model: root.prefs.keysAvailable && root.prefs.options.shortcuts && !root.prefs.conflicts.includes(action)
                                    ? root.prefs.shortcuts[action].replace("Return", "Enter").replace("Escape", "Esc").split("+")
                                    : ["ambient control " + action]
                                Rectangle {
                                    required property string modelData
                                    width: key.implicitWidth + 17; height: 29
                                    color: S.raised; border.color: "#39434d"; radius: 6
                                    Copy { id: key; anchors.centerIn: parent; text: modelData; color: S.sub; size: 12; strong: true }
                                }
                            }
                        }
                    }
                }
            }
        }
        Copy { Layout.fillWidth: true; text: "The precision lens keeps a single screen crop in memory until it closes."; color: S.dim; size: 13; wrapMode: Text.Wrap }
    }
    PageScroll {
        id: voicePage
        Layout.fillWidth: true; Layout.fillHeight: true
        Layout.minimumHeight: 0
        visible: root.tab === 1
        Phrases {
            shell: root.shell
            onReveal: voicePage.contentY = Math.max(0, Math.min(y, voicePage.contentHeight - voicePage.height))
        }
    }
    Whistles {
        id: whistlePage
        shell: root.shell
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0
        visible: root.tab === 2
    }
    HandCommands {
        shell: root.shell
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0
        visible: root.tab === 3
    }
}
