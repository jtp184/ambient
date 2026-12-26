import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import "Style.js" as S

// A real, unmanaged window. It can release an i3 tile and still be used
// with no system tray. Only its visible shape takes pointer input.
Window {
    id: dock
    required property var shell
    required property bool suppressed
    objectName: "dock"
    title: "Ambient dock"
    flags: Qt.Tool | Qt.FramelessWindowHint | Qt.BypassWindowManagerHint
           | Qt.WindowStaysOnTopHint | Qt.WindowDoesNotAcceptFocus
    transientParent: null
    visible: shell.prefs.compact && !suppressed
    color: "transparent"
    property bool expanded: false
    readonly property var appearance: shell.prefs.appearance
    readonly property string position: appearance.dock_position
    // Anchor the grip, including when the controls flip above it mid-drag.
    readonly property bool free: !!grip.dragPosition || position === "free"
    readonly property real gripX: grip.dragPosition ? grip.dragPosition.x : appearance.dock_x
    readonly property real gripY: grip.dragPosition ? grip.dragPosition.y : appearance.dock_y
    readonly property bool bottom: free ? gripY > display.height / 2 : position.startsWith("bottom")
    readonly property var display: grip.dragPosition ? grip.dragPosition.screen :
        shell.prefs.screens.find(s => s.name === appearance.dock_screen)
        || shell.prefs.screens.reduce((a, b) => a.width*a.height >= b.width*b.height ? a : b)
    readonly property bool icons: appearance.compact_icons && !expanded
    readonly property string mode: shell.prefs.control ? "Control" : shell.prefs.rehearsing ? "Practice" : shell.camera ? "Preview" :
                                   shell.busy ? "Starting" : "Ambient"
    readonly property color signalColor: shell.live.confirm || shell.prefs.control ? S.amber : S.accent
    readonly property string devices: (shell.camera ? (shell.prefs.hands ? "Camera + hands" : "Camera on") :
        shell.busy ? "Starting camera" : "Camera off") + "   ·   " + shell.micLabel
    readonly property bool canSpeakOnce: shell.hotkeyVoice && shell.voiceReady
    readonly property bool idle: !shell.requesting && !shell.audio.blocked

    width: expanded ? Math.max(300, head.implicitWidth + 12) : head.implicitWidth + 12
    height: 44 + (expanded ? body.implicitHeight + 20 : 0)
    function clamp(value, limit) { return Math.round(Math.max(0, Math.min(limit, value))) }
    x: display.x + (free ? clamp(gripX, display.width - width) :
        position.endsWith("left") ? 16 : position.endsWith("right") ?
        display.width - width - 16 : Math.round((display.width - width) / 2))
    y: display.y + (free ?
        clamp(gripY - head.y, display.height - height) :
        bottom ? display.height - height - 14 : 14)
    onWidthChanged: if (visible) desk.mask(dock)
    onHeightChanged: if (visible) desk.mask(dock)
    onVisibleChanged: {
        expanded = false
        if (visible) desk.mask(dock)
    }
    Timer {
        running: dock.expanded && !hover.hovered && !grip.pressed
        interval: 4000
        onTriggered: dock.expanded = false
    }
    Rectangle {
        anchors.fill: parent
        radius: 18
        color: S.rail
        border.color: hover.hovered ? dock.signalColor : "#47545c"
        HoverHandler { id: hover }
        RowLayout {
            id: head
            width: parent.width - 12
            anchors.horizontalCenter: parent.horizontalCenter
            y: dock.expanded && dock.bottom ? parent.height - 44 : 0
            height: 44
            spacing: 2
            MouseArea {
                id: grip
                objectName: "dockGrip"
                Layout.preferredWidth: 22; Layout.fillHeight: true
                hoverEnabled: true
                cursorShape: pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor
                ToolTip.visible: containsMouse && !pressed
                ToolTip.text: "Drag to move dock"
                Accessible.name: "Move dock"
                property var dragPosition: null
                property point offset
                onPressed: mouse => {
                    const p = mapToGlobal(mouse.x, mouse.y)
                    offset = Qt.point(p.x - dock.x, p.y - dock.y - head.y)
                }
                onPositionChanged: mouse => {
                    if (!pressed) return
                    const p = mapToGlobal(mouse.x, mouse.y)
                    const s = shell.prefs.screens.find(s => p.x >= s.x && p.x < s.x + s.width &&
                                                         p.y >= s.y && p.y < s.y + s.height)
                    if (!s) return
                    dragPosition = {
                        screen: s,
                        x: dock.clamp(p.x - s.x - offset.x, s.width - dock.width),
                        y: dock.clamp(p.y - s.y - offset.y, s.height - head.height)
                    }
                }
                onReleased: {
                    if (dragPosition) {
                        desk.moveDock(dragPosition.screen.name, dragPosition.x, dragPosition.y)
                        dragPosition = null
                    }
                }
                onCanceled: dragPosition = null
                Grid {
                    anchors.centerIn: parent
                    columns: 2; spacing: 3
                    Repeater {
                        model: 6
                        Rectangle { width: 3; height: 3; radius: 1.5; color: grip.containsMouse ? S.accent : S.dim }
                    }
                }
            }
            Button {
                id: restore
                objectName: "dockRestore"
                Layout.fillWidth: true
                Layout.preferredHeight: 34
                implicitWidth: mark.implicitWidth + 18
                Accessible.name: "Open Ambient · " + dock.mode + " · " + dock.devices
                hoverEnabled: true
                ToolTip.visible: hovered && !dock.expanded
                ToolTip.delay: 450
                ToolTip.text: "Show panel   ·   " + dock.devices
                background: Rectangle { radius: 13; color: restore.hovered ? S.raised : "transparent" }
                contentItem: Item {
                    Row {
                        id: mark
                        anchors.left: parent.left; anchors.leftMargin: 5
                        anchors.verticalCenter: parent.verticalCenter
                        spacing: 8
                        Image {
                            anchors.verticalCenter: parent.verticalCenter
                            width: 24; height: 24
                            sourceSize: Qt.size(48,48)
                            source: "ambient.svg"
                        }
                        Copy {
                            anchors.verticalCenter: parent.verticalCenter
                            visible: !dock.icons
                            text: dock.mode
                            size: 13; strong: true
                            color: shell.prefs.control ? S.amber : S.text
                        }
                        Glyph {
                            anchors.verticalCenter: parent.verticalCenter
                            visible: shell.camera || shell.busy
                            name: "camera"; width: 16
                            color: shell.busy || shell.prefs.control ? S.amber : S.accent
                        }
                        Glyph {
                            anchors.verticalCenter: parent.verticalCenter
                            visible: shell.prefs.mic !== "off"
                            name: "mic"; width: 16
                            color: shell.micOn && !shell.audio.blocked ? S.accent : S.amber
                        }
                    }
                }
                onClicked: desk.action("show")
                HoverHandler { cursorShape: Qt.PointingHandCursor }
            }
            Rectangle { width: 1; height: 15; color: S.line }
            ActionButton {
                visible: shell.audio.busy
                small: true; quiet: true; glyph: "speaker"; tint: S.accent
                help: "Stop playback"; onClicked: desk.playback.stop()
            }
            ActionButton {
                objectName: "dockStop"
                visible: shell.activeCapture
                quiet: true; small: true; danger: true
                glyph: "stop"
                help: "Stop all   ·   " + shell.shortKey("stop")
                onClicked: desk.action("stop")
            }
            ActionButton {
                objectName: "dockExpand"
                quiet: true; small: true; glyph: "down"
                tint: S.sub
                rotation: dock.bottom === dock.expanded ? 0 : 180
                help: dock.expanded ? "Collapse dock" : "Quick controls"
                onClicked: {
                    if (!dock.expanded && !shell.activeCapture) desk.detectCameras()
                    dock.expanded = !dock.expanded
                }
            }
        }
        ColumnLayout {
            id: body
            visible: dock.expanded
            anchors.horizontalCenter: parent.horizontalCenter
            y: dock.bottom ? 14 : 48
            width: parent.width - 28
            spacing: 10
            Rectangle {
                Layout.fillWidth: true
                radius: 10; color: S.surface
                implicitHeight: summary.implicitHeight + 20
                ColumnLayout {
                    id: summary
                    anchors.centerIn: parent
                    width: parent.width - 22; spacing: 5
                    Copy { Layout.fillWidth: true; text: dock.devices; size: 13; strong: true; wrapMode: Text.Wrap }
                    Copy {
                        Layout.fillWidth: true; size: 12; color: S.sub
                        text: S.label(shell.prefs.profile) + (shell.camera ? "   ·   " + shell.live.status : "   ·   " + "No tracking")
                    }
                }
            }
            ActionButton {
                objectName: "dockCamera"
                visible: !shell.busy && !shell.prefs.canRequest
                Layout.fillWidth: true; small: true
                readonly property bool canStart: shell.cameraStep.action === "camera"
                glyph: canStart ? "camera" : "Setup"
                text: canStart ? "Start camera in Preview" : "Open setup"
                onClicked: {
                    dock.expanded = false
                    if (canStart) desk.action("camera")
                    else { desk.action("show"); shell.go("Setup") }
                }
            }
            ActionButton {
                objectName: "dockOnce"
                visible: shell.prefs.canRequest && shell.prefs.mic === "off" && dock.canSpeakOnce
                Layout.fillWidth: true; small: true
                enabled: dock.idle
                text: "Mic for one command"; glyph: "voice"
                onClicked: { dock.expanded = false; desk.action("speak-once") }
            }
            RowLayout {
                visible: shell.prefs.canRequest && shell.prefs.mic === "off" &&
                         (shell.voiceReady || shell.whistlesEnabled)
                spacing: 6
                ActionButton {
                    objectName: "dockVoice"
                    Layout.fillWidth: true; small: true
                    visible: shell.voiceReady; enabled: dock.idle
                    text: "Start voice"
                    help: "Keep the microphone on for armed commands"
                    onClicked: desk.action("use-voice")
                }
                ActionButton {
                    objectName: "dockWhistles"
                    Layout.fillWidth: true; small: true
                    visible: shell.whistlesEnabled; enabled: dock.idle
                    text: "Whistles only"
                    onClicked: desk.action("use-whistles")
                }
            }
            RowLayout {
                visible: shell.prefs.mic !== "off"
                spacing: 6
                ActionButton {
                    objectName: "dockArm"
                    Layout.fillWidth: true; small: true
                    visible: shell.voice && shell.prefs.canRequest && shell.hotkeyVoice && !shell.prefs.oneCommand
                    enabled: !shell.live.confirm && !shell.live.armed && !shell.live.listening
                    glyph: "voice"; text: "Speak once"
                    onClicked: { dock.expanded = false; desk.action("arm") }
                }
                ActionButton {
                    objectName: "dockMute"
                    Layout.fillWidth: true; small: true
                    text: "Mic off"; glyph: "muted"
                    onClicked: desk.action("mic-off")
                }
            }
            ActionButton {
                objectName: "dockCancel"
                visible: shell.requesting
                Layout.fillWidth: true; small: true; glyph: "close"
                text: "Cancel request"
                onClicked: desk.action("cancel")
            }
            ActionButton {
                objectName: "dockPreview"
                visible: shell.prefs.control || shell.prefs.rehearsing
                Layout.fillWidth: true; small: true
                glyph: "eye"; text: shell.prefs.rehearsing ? "End practice" : "Switch to Preview"
                onClicked: desk.action("preview")
            }
            RowLayout {
                Layout.fillWidth: true; spacing: 6
                ActionButton {
                    Layout.fillWidth: true; small: true; primary: true
                    text: "Open panel"; glyph: "panel"
                    onClicked: desk.action("show")
                }
                ActionButton {
                    small: true; glyph: "Settings"
                    help: "Dock settings"
                    onClicked: { desk.action("show"); shell.settings(4) }
                }
                ActionButton {
                    objectName: "dockQuit"
                    small: true; quiet: true; glyph: "power"; danger: true
                    help: "Quit Ambient and stop all inputs"
                    onClicked: Qt.quit()
                }
            }
        }
    }
}
