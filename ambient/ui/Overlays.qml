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
    readonly property bool overlay: guide.active || live.lens || live.capturing
    readonly property bool requesting: shell.requesting || !!live.tune.count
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
            // A quick retry can destroy this window before the next frame.
            Timer {
                interval: 0
                running: curtain.visible && curtain.here
                onTriggered: desk.activateOverlay(curtain)
            }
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
        Timer { interval: 0; running: lens.visible; onTriggered: desk.activateOverlay(lens) }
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
        Rectangle {
            objectName: "lensTarget"
            visible: root.live.confirm && root.live.outline.length === 4
            x: root.live.outline[0] || 0; y: root.live.outline[1] || 0
            width: root.live.outline[2] || 0; height: root.live.outline[3] || 0
            color: "transparent"; border.width: 3; border.color: S.amber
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
                    text: root.live.confirm ? root.live.prompt +
                          (root.live.onTarget ? "    ·    Press Enter" : "    ·    Look back and press Enter") +
                          root.shell.handHint + "    ·    " + root.live.remaining + "s" :
                          root.live.tune.count ? root.live.tune.title + "    ·    " + root.live.tune.detail :
                          root.live.armed ? root.shell.armHint : root.live.listening ? "Listening…" :
                          !root.live.ready ? root.live.status :
                          "Z   " + (root.live.zoomed ? "Zoom out" : "Zoom in") + "       G   Point       F   Focus"
                }
                Copy { visible: !root.live.confirm; size: 12; color: S.dim; text: root.live.lensSeconds + "s" }
                ActionButton { text: root.live.confirm ? "Cancel" : "Exit lens"; glyph: "close"; small: true; quiet: true; onClicked: desk.action("cancel") }
                ActionButton { objectName: "lensStop"; text: "Stop all"; danger: true; small: true; onClicked: desk.action("stop") }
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
        visible: root.shell.camera && !root.shell.dictating && !root.overlay && root.live.valid && root.prefs.options.show_marker
                 && (root.requesting || (!root.prefs.appearance.marker_on_demand && !root.shell.quietBackground))
        color: "transparent"
        width: 38; height: 38
        x: root.live.x - 19; y: root.live.y - 19
        Component.onCompleted: desk.mask(marker)
        GazeRing { settled: root.live.ready }
    }
    FeedbackBar {
        id: status
        shell: root.shell
        dockWindow: dock
        outlineWindow: outline
        suppressed: root.overlay
        requesting: root.requesting
        flags: root.passive
    }
}
