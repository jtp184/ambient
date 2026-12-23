import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import "Style.js" as S

PageScroll {
    id: root
    required property var shell
    readonly property var options: shell.prefs.appearance
    readonly property var displays: ["auto"].concat(shell.prefs.screens.map(s => s.name))
    readonly property var positions: ["top-left", "top", "top-right", "bottom-left", "bottom", "bottom-right"]
    Section {
        heading: "Work in the background"
        description: "Hide the panel with Ctrl+H. Click the Ambient symbol in the dock or launch Ambient again to bring it back."
        RowLayout {
            Layout.fillWidth: true
            spacing: 22
            Rectangle {
                Layout.preferredWidth: 210
                Layout.preferredHeight: 114
                color: S.base; border.color: S.line; radius: 10
                Repeater {
                    model: root.positions
                    Button {
                        id: spot
                        required property string modelData
                        required property int index
                        readonly property bool here: root.options.dock_position === modelData
                        objectName: "dockPosition-" + modelData
                        Accessible.name: "Dock " + modelData.replace("-", " ")
                        hoverEnabled: true
                        width: 62; height: 38
                        x: 10 + (index%3)*64; y: index < 3 ? 4 : 72
                        background: Rectangle {
                            radius: 8
                            color: spot.hovered ? S.raised : "transparent"
                            border.color: spot.visualFocus ? S.text : "transparent"
                        }
                        contentItem: Item {
                            Rectangle {
                                anchors.centerIn: parent
                                width: 48; height: 16; radius: 8
                                color: spot.here ? S.accent : S.line
                                Rectangle { x: 5; y: 4; width: 8; height: 8; radius: 4; color: S.base }
                                Rectangle { x: 17; y: 6; width: 24; height: 4; radius: 2; color: S.base }
                            }
                        }
                        onClicked: desk.edit("appearance.dock_position", modelData)
                        HoverHandler { cursorShape: Qt.PointingHandCursor }
                    }
                }
                Copy {
                    anchors.centerIn: parent
                    text: S.label(root.options.dock_position.replace("-", " "))
                    size: 12; color: S.sub
                }
            }
            ColumnLayout {
                Layout.fillWidth: true; spacing: 9
                Copy { text: "Dock display"; strong: true }
                Picker {
                    objectName: "dockScreen"
                    Accessible.name: "Dock display"
                    Layout.fillWidth: true
                    model: ["Largest display"].concat(root.shell.prefs.screens.map(s => S.label(s.label) + "   ·   " + s.name))
                    currentIndex: root.displays.indexOf(root.options.dock_screen)
                    displayText: currentIndex < 0 ? "Disconnected · using largest" : currentText
                    onActivated: i => desk.edit("appearance.dock_screen", root.displays[i])
                }
                ActionButton {
                    text: "Try the dock"; glyph: "dock"; small: true
                    onClicked: desk.action("hide")
                }
            }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: S.divider }
        Repeater {
            model: [
                ["quiet_background", "Quiet background", "While you work in another app, hide the idle ring and routine notices. Keep input indicators, requests, Preview results and errors."],
                ["compact_icons", "Icons only", "Keep the camera, mic and stop controls visible. An amber camera means Control or startup."],
                ["hide_on_control", "Hide when Control starts", "Move to the dock after you enable desktop control."],
                ["close_to_dock", "Close to dock during capture", "Keep inputs on when you close the panel. Use the dock’s power button to quit."],
                ["marker_on_demand", "Show the ring only for commands", "With the marker on in Tracking, hide it between requests. The lens always shows it."]
            ]
            OptionRow {
                required property var modelData
                title: modelData[1]; detail: modelData[2]
                Toggle {
                    objectName: modelData[0]
                    Accessible.name: modelData[1]
                    checked: root.options[modelData[0]]
                    onToggled: desk.edit("appearance." + modelData[0], checked)
                }
            }
        }
    }
}
