import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import QtQml.Models
import "Style.js" as S

Item {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var live: shell.live
    readonly property var guide: desk.guideState
    readonly property var msg: shell.msg
    readonly property string gestureHint: live.canGesture ? " or hold a thumbs-up" : ""
    readonly property bool overlay: guide.active || live.lens || live.capturing
    readonly property bool requesting: !!live.aim || live.armed || live.listening || live.confirm
    readonly property int floating: Qt.Tool | Qt.FramelessWindowHint | Qt.BypassWindowManagerHint | Qt.WindowStaysOnTopHint
    readonly property int passive: floating | Qt.WindowTransparentForInput | Qt.WindowDoesNotAcceptFocus

    Dock { id: dock; shell: root.shell; suppressed: root.overlay }

    Instantiator {
        model: root.guide.active ? root.prefs.screens : []
        delegate: Window {
            id: curtain
            required property var modelData
            objectName: "guide-" + modelData.name
            readonly property bool here: root.guide.screen === modelData.name
            readonly property bool practicing: !!root.guide.practice
            readonly property bool low: root.guide.y > 0.73
            readonly property var current: root.prefs.screens.find(s => s.name === root.guide.screen)
            title: practicing ? "Ambient pointing practice" : "Ambient calibration"
            flags: root.floating
            transientParent: null
            x: modelData.x; y: modelData.y
            width: modelData.width; height: modelData.height
            color: here ? "#11191b" : "#0d1114"
            visible: root.guide.active
            function activate() { if (visible && here) desk.activateOverlay(curtain) }
            onVisibleChanged: if (visible && here) Qt.callLater(activate)
            onHereChanged: if (visible && here) Qt.callLater(activate)
            Shortcut { sequence: "Escape"; enabled: curtain.here; onActivated: desk.action("cancel") }
            Shortcut { sequence: "Backspace"; enabled: curtain.here && !curtain.practicing; onActivated: desk.action("back") }
            Loader {
                anchors.fill: parent
                active: curtain.here && curtain.practicing
                sourceComponent: PracticeBoard {
                    trial: root.guide.practice || ({})
                    display: curtain.modelData
                    live: root.live
                }
            }
            ColumnLayout {
                visible: !curtain.here && !!curtain.current
                anchors.centerIn: parent; spacing: 20
                Glyph {
                    Layout.alignment: Qt.AlignHCenter
                    name: "arrow"; width: 40; color: S.accent
                    rotation: curtain.current ? Math.atan2(curtain.current.y + curtain.current.height/2 - curtain.y - curtain.height/2,
                                                          curtain.current.x + curtain.current.width/2 - curtain.x - curtain.width/2) * 180 / Math.PI : 0
                }
                Copy {
                    Layout.alignment: Qt.AlignHCenter; size: 22; color: S.sub
                    text: curtain.current ? "Look at " + S.label(curtain.current.label) : ""
                }
            }
            Item {
                visible: curtain.here && !curtain.practicing
                width: 82; height: 82
                x: (root.guide.x || 0) * curtain.width - 41
                y: (root.guide.y || 0) * curtain.height - 41
                Rectangle { anchors.fill: parent; radius: 42; color: "#132b29" }
                Rectangle { width: 49; height: 49; radius: 25; anchors.centerIn: parent; color: "#265046" }
                Rectangle { anchors.centerIn: parent; width: 18; height: 18; radius: 9; color: S.accent }
                Rectangle { anchors.centerIn: parent; width: 6; height: 6; radius: 3; color: S.ink }
                Canvas {
                    anchors.fill: parent
                    property real progress: root.guide.progress || 0
                    onProgressChanged: requestPaint()
                    onPaint: {
                        const ctx = getContext("2d")
                        ctx.clearRect(0,0,width,height)
                        ctx.lineWidth=3.25
                        ctx.lineCap="round"
                        ctx.strokeStyle=S.accent
                        ctx.beginPath()
                        ctx.arc(41,41,33,-Math.PI/2,-Math.PI/2+Math.PI*2*progress)
                        ctx.stroke()
                    }
                }
            }
            ColumnLayout {
                visible: curtain.here && !curtain.practicing
                anchors.horizontalCenter: parent.horizontalCenter
                y: curtain.low ? 26 : parent.height - height - 30
                spacing: 8
                Copy {
                    Layout.alignment: Qt.AlignHCenter; size: 17; strong: true
                    text: root.guide.hint || ""
                }
                Copy {
                    Layout.alignment: Qt.AlignHCenter; color: S.sub
                    text: (root.guide.checking ? "Checking accuracy" : "Calibrating") + "   ·   " + root.guide.number + " of " + root.guide.total
                }
            }
            RowLayout {
                visible: !curtain.practicing
                anchors.right: parent.right; anchors.rightMargin: 20
                y: curtain.low ? 24 : parent.height - height - 28
                ActionButton { text: "Back"; small: true; quiet: true; visible: curtain.width > 760 && root.guide.number > 1; onClicked: desk.action("back") }
                ActionButton { text: "Exit"; small: true; glyph: "close"; help: "Leave calibration with the camera on"; onClicked: desk.action("cancel") }
                ActionButton { text: "Stop all"; small: true; danger: true; onClicked: desk.action("stop") }
            }
            RowLayout {
                visible: !curtain.practicing
                anchors.left: parent.left; anchors.leftMargin: 24
                y: curtain.low ? 30 : parent.height - height - 35
                spacing: 8
                Glyph { name: "camera"; color: S.accent; width: 18 }
                Copy { text: "Camera on"; size: 13; color: S.accent }
            }
        }
    }
    Window {
        id: lens
        objectName: "lens"
        title: "Ambient precision lens"
        visible: root.live.lens
        x: root.live.display.x; y: root.live.display.y
        width: root.live.display.width; height: root.live.display.height
        flags: root.floating
        transientParent: null
        color: S.base
        onVisibleChanged: if (visible) Qt.callLater(desk.activateOverlay, lens)
        Shortcut { sequence: "Escape"; enabled: lens.visible; onActivated: desk.action("cancel") }
        Shortcut { sequence: "Z"; enabled: lens.visible && !root.live.confirm; autoRepeat: false; onActivated: desk.action("lens") }
        Shortcut { sequence: "G"; enabled: lens.visible && !root.live.confirm; autoRepeat: false; onActivated: desk.action("point") }
        Shortcut { sequence: "F"; enabled: lens.visible && !root.live.confirm; autoRepeat: false; onActivated: desk.action("focus") }
        Shortcut { sequence: "Return"; enabled: lens.visible && root.live.confirm; autoRepeat: false; onActivated: desk.action("confirm") }
        Image {
            anchors.fill: parent
            source: lens.visible ? "image://session/lens/" + root.live.lensFrame : ""
            cache: false; fillMode: Image.Stretch; smooth: true
        }
        GazeRing {
            x: root.live.x - lens.x - width/2
            y: root.live.y - lens.y - height/2
            visible: root.live.valid
            settled: root.live.ready
        }
        Rectangle {
            id: lensBar
            property bool atBottom: false
            Connections {
                target: desk
                function onLiveChanged() {
                    if (!root.live.lens || !root.live.valid) return
                    const y = (root.live.y - lens.y) / lens.height
                    if (y < 0.2) lensBar.atBottom = true
                    else if (y > 0.45) lensBar.atBottom = false
                }
            }
            anchors.horizontalCenter: parent.horizontalCenter
            y: atBottom ? lens.height - height - 24 : 24
            radius: 12; color: S.rail; border.color: root.live.confirm ? S.amber : S.line
            width: Math.min(lens.width - 40, lensRow.implicitWidth + 30)
            height: lensRow.implicitHeight + 18
            RowLayout {
                id: lensRow
                anchors.centerIn: parent; width: parent.width - 30
                spacing: 13
                Glyph { name: "lens"; color: S.accent }
                Copy { strong: true; size: 14; text: root.live.zoom + "×   ·   " + (root.prefs.control ? "Control" : "Preview") }
                Rectangle { height: 17; width: 1; color: S.line }
                Copy {
                    Layout.fillWidth: true; size: 13; color: root.live.confirm ? S.amber : S.sub
                    wrapMode: Text.Wrap; elide: Text.ElideNone
                    text: root.live.confirm ? root.live.prompt + "    ·    Look back and press Enter" + root.gestureHint + "    ·    " + root.live.remaining + "s" :
                          root.live.armed ? root.shell.armHint : root.live.listening ? "Listening…" :
                          !root.live.ready ? root.live.status :
                          "Z   " + (root.live.zoomed ? "Zoom out" : "Zoom in") + "       G   Point       F   Focus"
                }
                Copy { visible: !root.live.confirm; size: 12; color: S.dim; text: root.live.lensSeconds + "s" }
                ActionButton { text: root.live.confirm ? "Cancel" : "Exit lens"; glyph: "close"; small: true; quiet: true; onClicked: desk.action("cancel") }
            }
        }
    }
    Window {
        id: outline
        objectName: "outline"
        flags: root.passive
        transientParent: null
        readonly property var rect: root.live.outline
        visible: root.live.confirm && !root.overlay && rect.length === 4
        x: rect[0] || 0; y: rect[1] || 0
        width: rect[2] || 8; height: rect[3] || 8
        color: S.amber
        onWidthChanged: if (width >= 8 && height >= 8) desk.mask(outline)
        onHeightChanged: if (width >= 8 && height >= 8) desk.mask(outline)
        onVisibleChanged: {
            if (!visible) return
            desk.mask(outline)
            Qt.callLater(() => { if (status.visible) status.raise() })
        }
    }
    Window {
        id: marker
        objectName: "marker"
        flags: root.passive
        transientParent: null
        visible: root.shell.camera && !root.overlay && root.live.valid && root.prefs.options.show_marker
                 && (!root.prefs.appearance.marker_on_demand || root.requesting)
        color: "transparent"
        width: 38; height: 38
        x: root.live.x - 19; y: root.live.y - 19
        Component.onCompleted: desk.mask(marker)
        GazeRing { settled: root.live.ready }
    }
    Window {
        id: status
        objectName: "status"
        flags: root.passive
        transientParent: null
        readonly property string hint: root.live.aim ?
            root.shell.aimLabel + "    ·    " + (root.live.ready ? "Enter" : root.live.status) +
            "    ·    Esc cancels    ·    " + root.live.aimSeconds + "s" :
            root.live.armed ? root.shell.armHint : root.live.listening ? "Listening…" :
            root.live.confirm ? root.live.prompt + "    ·    Look back and " + root.shell.commandHint("confirm") + root.gestureHint +
                                "    ·    " + root.live.remaining + "s    ·    Cancel with " + root.shell.shortKey("cancel") :
            root.shell.feedback || (root.prefs.control ? "Control" : "Preview")
        readonly property var display: root.live.display
        readonly property bool overWindow: outline.visible && outline.width > 48
        readonly property real center: overWindow ? outline.x + outline.width / 2 : display.x + display.width / 2
        visible: !root.overlay && (root.prefs.compact ?
                   (root.requesting || !!root.msg.text) :
                   (root.shell.camera && (!root.shell.active || (root.prefs.linux && !!root.live.aim) || root.live.armed || root.live.listening || root.live.confirm)))
        width: Math.min(display.width - 28, overWindow ? Math.max(360, outline.width - 50) : 760, Math.max(164, caption.implicitWidth + 33))
        height: Math.max(38, caption.implicitHeight + 18)
        x: Math.max(display.x + 14, Math.min(center - width/2, display.x + display.width - width - 14))
        readonly property bool belowDock: dock.visible && dock.display.name === display.name && !dock.bottom
        y: overWindow ? Math.max(display.y + (belowDock ? dock.height + 24 : 14), Math.min(outline.y + outline.height * 0.22 - height/2, display.y + display.height - height - 14)) :
                        belowDock ? display.y + display.height - height - 18 : display.y + 14
        color: "transparent"
        onWidthChanged: if (visible) desk.mask(status)
        onHeightChanged: if (visible) desk.mask(status)
        onVisibleChanged: if (visible) desk.mask(status)
        Rectangle {
            anchors.fill: parent
            radius: 18; color: S.rail; border.color: root.live.confirm ? S.amber : S.line
            Rectangle {
                visible: root.live.canGesture
                anchors.bottom: parent.bottom
                width: parent.width * root.live.handProgress
                height: 4; color: S.accent
            }
            RowLayout {
                id: caption
                anchors.centerIn: parent
                width: parent.width - 26
                spacing: 10
                Glyph { name: "camera"; width: 16; color: S.accent; visible: root.shell.camera }
                Glyph { name: "mic"; width: 16; color: root.live.listening ? S.amber : S.accent; visible: root.shell.micOn }
                Copy { text: "Ambient"; size: 13; strong: true }
                Rectangle { height: 13; width: 1; color: S.line }
                Copy {
                    Layout.fillWidth: true
                    wrapMode: Text.Wrap; elide: Text.ElideNone
                    text: status.hint
                    color: root.live.confirm ? S.amber : S.sub; size: 13
                }
            }
        }
    }
}
