import QtQuick
import QtQuick.Layouts
import "Style.js" as S

// A passive, click-through prompt on the display of the current request.
// No keyboard focus is needed to teach a tune or show a confirmation.
Window {
    id: bar
    required property var shell
    required property var dockWindow
    required property var outlineWindow
    required property bool suppressed
    required property bool requesting
    readonly property var prefs: shell.prefs
    readonly property var live: shell.live
    readonly property var tune: live.tune
    readonly property bool guiding: !!tune.count && !live.confirm && !live.armed && !live.listening
    readonly property bool routine: shell.msg.kind === "done" || shell.msg.kind === "info"
    readonly property bool dormant: !requesting && (!shell.msg.text || (shell.quietBackground && routine))
    // An idle indicator belongs in one predictable corner. Never chase gaze
    // across displays while someone is reading or after a command completes.
    readonly property var display: dormant ? dockWindow.display :
        !requesting ? (shell.msg.display || dockWindow.display) :
        prefs.compact && !live.valid && !live.confirm ? dockWindow.display : live.display
    readonly property bool overWindow: outlineWindow.visible && outlineWindow.width > 48
    readonly property real center: overWindow ? outlineWindow.x + outlineWindow.width / 2 : display.x + display.width / 2
    readonly property bool touchesDock: dockWindow.visible && dockWindow.display.name === display.name &&
        x < dockWindow.x + dockWindow.width + 10 && x + width > dockWindow.x - 10
    readonly property color tint: live.confirm ? S.amber : shell.msg.kind === "error" && !requesting ? S.red : S.accent
    readonly property string heading: dormant ? dockWindow.mode : live.confirm ? live.prompt :
        guiding ? tune.title : live.aim ? shell.aimLabel : shell.startingOnce ? "Starting mic for one command…" : live.armed ? shell.armHint :
        live.listening ? "Listening…" : shell.feedback || (prefs.control ? "Control" : "Preview")
    readonly property string detail: live.confirm ? shell.confirmGuide + "    ·    " + shell.shortKey("cancel") + " cancels" :
        guiding ? tune.detail : live.aim ? (live.ready ? "Enter" : live.status) + "    ·    Esc cancels" :
        prefs.oneCommand ? "Mic turns off after this command   ·   " + shell.shortKey("cancel") + " cancels" : ""
    readonly property real progress: guiding ? tune.pause : live.confirm ?
        Math.max(0, Math.min(1, 1000 * live.remaining / prefs.timing.confirm_ms)) : 0

    objectName: "status"
    title: "Ambient feedback"
    transientParent: null
    visible: !suppressed && (prefs.compact ? !dormant :
        shell.camera && (!shell.active || (prefs.linux && !!live.aim) || live.armed || live.listening || live.confirm || !!live.tune.count))
    width: Math.min(display.width - 28, overWindow ? Math.max(400, outlineWindow.width - 50) : 740,
                    Math.max(guiding ? 360 : dormant ? 108 : 158, row.implicitWidth + (dormant ? 26 : 34)))
    height: dormant ? 32 : Math.max(38, row.implicitHeight + (detail ? 23 : 18))
    x: dormant && dockWindow.position.endsWith("right") ? display.x + display.width - width - 16 :
        dormant && dockWindow.position.endsWith("left") ? display.x + 16 :
        Math.max(display.x + 14, Math.min(center - width/2, display.x + display.width - width - 14))
    y: {
        const top = display.y + 14 + (touchesDock && !dockWindow.bottom ? dockWindow.height + 10 : 0)
        const bottom = display.y + display.height - height - 14 - (touchesDock && dockWindow.bottom ? dockWindow.height + 10 : 0)
        if (dormant) return dockWindow.bottom ? bottom : top
        if (overWindow) return Math.max(top, Math.min(bottom, outlineWindow.y + outlineWindow.height * 0.22 - height/2))
        return touchesDock && !dockWindow.bottom ? bottom : top
    }
    color: "transparent"
    onWidthChanged: if (visible) desk.mask(bar)
    onHeightChanged: if (visible) desk.mask(bar)
    onVisibleChanged: if (visible) desk.mask(bar)
    Rectangle {
        anchors.fill: parent
        radius: 18; color: S.rail
        border.color: bar.requesting ? Qt.alpha(bar.tint,0.72) : "#47545c"
        RowLayout {
            id: row
            anchors.centerIn: parent
            anchors.verticalCenterOffset: bar.detail ? -2 : 0
            width: parent.width - (bar.dormant ? 24 : 32)
            spacing: bar.dormant ? 8 : 12
            Row {
                visible: !bar.guiding
                spacing: 7
                Glyph {
                    visible: bar.shell.camera
                    name: "camera"; width: 16
                    color: bar.prefs.control ? S.amber : S.accent
                }
                Glyph {
                    visible: bar.shell.micOn
                    name: bar.live.listening ? "voice" : "mic"; width: 16
                    color: bar.live.listening ? S.amber : S.accent
                }
            }
            TuneLine {
                objectName: "guidedNotes"
                visible: bar.guiding
                Layout.preferredWidth: 112; Layout.preferredHeight: 36
                pattern: bar.tune.pattern || ""
                heard: bar.tune.count || 0
            }
            Copy {
                visible: !bar.requesting && !bar.dormant
                text: "Ambient"; size: 13; strong: true
            }
            Rectangle { height: bar.detail ? 28 : 14; width: 1; color: S.line }
            ColumnLayout {
                Layout.fillWidth: true; spacing: 3
                Copy {
                    objectName: "feedbackHeading"
                    Layout.fillWidth: true; wrapMode: Text.Wrap; elide: Text.ElideNone
                    text: bar.heading
                    color: bar.dormant ? S.sub : bar.tint
                    strong: bar.requesting; size: bar.requesting ? 14 : 13
                }
                Copy {
                    visible: !!bar.detail
                    Layout.fillWidth: true; wrapMode: Text.Wrap; elide: Text.ElideNone
                    text: bar.detail; color: S.sub; size: 12
                }
            }
            Copy {
                visible: bar.live.confirm || !!bar.live.aim
                text: (bar.live.confirm ? bar.live.remaining.toFixed(1) : bar.live.aimSeconds) + "s"
                color: bar.tint; size: 14; strong: true
            }
        }
        Rectangle {
            visible: bar.guiding || bar.live.confirm
            height: 3; radius: 2; color: S.line
            anchors.bottom: parent.bottom; anchors.bottomMargin: 7
            anchors.horizontalCenter: parent.horizontalCenter; width: parent.width - 40
            Rectangle {
                height: parent.height; radius: 2
                width: parent.width * bar.progress
                color: bar.guiding && !bar.tune.complete ? S.dim : bar.tint
            }
        }
        Rectangle {
            visible: bar.live.canGesture
            height: 3; radius: 2; color: S.accent
            anchors.bottom: parent.bottom; anchors.bottomMargin: 3
            anchors.horizontalCenter: parent.horizontalCenter
            width: (parent.width - 40) * bar.live.handProgress
        }
    }
}
