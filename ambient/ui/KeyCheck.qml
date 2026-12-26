import QtQuick
import QtQuick.Layouts
import "Style.js" as S

PageScroll {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property bool available: visible && !shell.activeCapture && !prefs.review
    property string last: ""
    onVisibleChanged: last = ""
    onAvailableChanged: last = ""
    Section {
        description: root.available ?
            "Hold " + root.prefs.options.modifiers + " and press a key below. The matching action lights up without running." :
            root.prefs.review ? "Review your gaze results before testing keys." :
            "Stop the camera and microphone to test shortcuts locally."
        RowLayout {
            Layout.fillWidth: true
            Copy {
                objectName: "detectedKey"
                visible: root.available
                Layout.fillWidth: true; wrapMode: Text.Wrap
                text: root.last || "Waiting for a shortcut"
                color: root.last ? S.accent : S.sub; strong: true
            }
            ActionButton {
                visible: root.shell.activeCapture && !root.prefs.review
                text: "Stop inputs to test"; small: true; onClicked: desk.action("stop")
            }
            ActionButton {
                objectName: "keySettings"
                text: "Change modifiers"; glyph: "Commands"; small: true
                onClicked: root.shell.commandsPage(0)
            }
        }
    }
    Section {
        visible: root.available
        GridLayout {
            Layout.fillWidth: true
            columns: width >= 756 ? 3 : 2
            columnSpacing: 16; rowSpacing: 10
            Repeater {
                model: S.hotkeys
                RowLayout {
                    id: binding
                    required property var modelData
                    readonly property string keys: root.prefs.shortcuts[modelData[0]]
                    readonly property string label: S.key(keys) + "   ·   " + modelData[1]
                    readonly property bool matched: root.last === label
                    Layout.fillWidth: true; Layout.preferredWidth: 220
                    spacing: 10
                    Rectangle {
                        width: 64; height: 32; radius: 6
                        color: binding.matched ? S.wash : S.raised
                        border.color: binding.matched ? S.accent : S.line
                        Copy {
                            anchors.centerIn: parent
                            text: S.key(binding.keys).split("+").pop()
                            strong: true; color: binding.matched ? S.accent : S.text
                        }
                    }
                    Copy {
                        Layout.fillWidth: true; wrapMode: Text.Wrap
                        text: binding.modelData[1]
                        color: binding.matched ? S.accent : S.sub
                    }
                    Shortcut {
                        sequence: binding.keys.replace("Super", "Meta")
                        enabled: root.available && root.shell.active
                        autoRepeat: false
                        onActivated: root.last = binding.label
                    }
                }
            }
        }
    }
}
