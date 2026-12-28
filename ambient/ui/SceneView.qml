import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "Style.js" as S

Rectangle {
    id: root
    required property var shell
    readonly property var scene: desk.scene.state
    readonly property string source: scene.source
    readonly property bool layout: source === "desk"
    readonly property bool frozen: source === "hands" && desk.hands.preview.captured
    readonly property bool compact: width < 750 || height < 420
    readonly property bool working: !!scene.phase && scene.phase !== "drawing"
    readonly property bool playing: scene.live
    readonly property bool spatial: layout || mode === "splats"
    readonly property bool selected: scene.focus >= 0
    readonly property bool downloading: shell.prefs.download === "depth"
    readonly property bool hasModel: shell.prefs.models.depth === "ready"
    property string mode: "splats"
    property real yaw: 0
    property real pitch: 0
    property real zoom: 1
    radius: 16; color: "#141b20"; border.color: S.line
    clip: true

    function configure() {
        if (visible)
            desk.scene.configure(mode, stage.width, stage.height, yaw, pitch, zoom)
    }
    function reset() {
        if (scene.following) desk.scene.setFollowing(false)
        monitors.pinned = ""
        yaw = source === "desk" ? -18 : -9
        pitch = source === "desk" ? 21 : 4
        zoom = 1
        redraw.restart()
    }
    function turn(x, y) {
        if (scene.following) desk.scene.setFollowing(false)
        const limit = layout ? 55 : 19
        yaw = Math.max(-limit, Math.min(limit, x))
        pitch = Math.max(layout ? 3 : -14, Math.min(layout ? 50 : 14, y))
        redraw.restart()
    }
    function magnify(step) {
        zoom = Math.max(0.75, Math.min(2.5, Math.round((zoom + step) * 100) / 100))
        redraw.restart()
    }
    onSourceChanged: if (source) {
        mode = source === "desk" ? "splats" : "depth"
        reset()
        stage.forceActiveFocus()
    }
    onVisibleChanged: if (visible) redraw.restart()
    onModeChanged: redraw.restart()
    Timer { id: redraw; interval: 0; onTriggered: root.configure() }

    ColumnLayout {
        anchors.fill: parent
        anchors.margins: root.compact ? 10 : 15
        spacing: root.compact ? 7 : 12
        RowLayout {
            Layout.fillWidth: true; spacing: 6
            Glyph { visible: !root.compact; name: root.layout ? "scene" : "camera"; color: S.accent; width: 18 }
            Copy {
                Layout.fillWidth: true; strong: true
                text: root.layout ? "Desk model" : root.source === "gaze" ? "Gaze mirror" :
                    root.source === "hands" ? root.frozen ? "Captured pose" : "Hand mirror" : "Camera frame"
            }
            RowLayout {
                spacing: 1
                Repeater {
                    model: root.layout ? ["splats", "depth"] : ["color", "depth", "splats"]
                    ActionButton {
                        required property string modelData
                        objectName: "scene-" + modelData
                        small: true; quiet: true
                        selected: root.mode === modelData
                        tint: selected ? S.accent : S.sub
                        text: S.label(modelData)
                        onClicked: { root.mode = modelData; stage.forceActiveFocus() }
                    }
                }
            }
            Item { Layout.fillWidth: true; visible: !root.compact }
            ActionButton {
                objectName: "sceneFollow"
                visible: root.layout && root.shell.camera && !!root.scene.frame
                small: true; quiet: true; selected: root.scene.following
                glyph: "eye"; text: "Follow head"
                help: "Gently orbit the desk as you move your head. Drag to stop."
                onClicked: desk.scene.setFollowing(!root.scene.following)
            }
            Copy {
                visible: root.layout && root.hasModel && !root.shell.camera
                color: S.sub; size: 13
                text: root.compact ? "Camera off" : "Start the camera above to try depth"
            }
            ActionButton {
                objectName: "sceneCamera"
                visible: root.layout && (!root.hasModel || root.shell.camera)
                enabled: !root.shell.prefs.download || root.downloading
                small: true
                glyph: root.downloading ? "close" : root.hasModel ? "camera" : "download"
                text: root.downloading ? "Cancel" : root.hasModel ? "Full frame" :
                      S.needsReview(root.shell.prefs.models.depth) ? "Check model" : "Get depth model"
                help: root.hasModel ? "Use one full mirrored frame, including outside the gaze crop" :
                    "Inspect camera depth with the optional local model"
                onClicked: root.shell.inspectDepth("camera")
            }
            ActionButton {
                objectName: "sceneDesk"
                visible: root.source === "camera"
                small: true; glyph: "scene"
                text: root.compact ? "" : "Desk"
                help: "Clear this frame and return to the desk model"
                onClicked: desk.scene.open("desk")
            }
            ActionButton {
                objectName: "sceneLive"
                visible: !root.layout && !root.frozen && root.mode === "depth" && !!root.scene.frame
                enabled: root.playing || !root.scene.phase
                small: true; glyph: root.playing ? "pause" : "play"
                text: root.playing ? "Pause" : "Live"
                selected: root.playing
                help: root.playing ? "Finish the current estimate and freeze this view" :
                    "Update depth up to twice a second while this panel is active"
                onClicked: desk.scene.setLive(!root.playing)
            }
            ActionButton {
                objectName: "sceneRefresh"
                visible: !root.layout && !root.frozen && !root.scene.problem && !root.playing
                small: true; enabled: !root.scene.phase; glyph: "refresh"; text: root.width < 625 ? "" : "New frame"
                help: "Estimate depth again using the current camera view"
                onClicked: desk.scene.refresh()
            }
            ActionButton {
                objectName: "exitScene"
                small: true; quiet: true; glyph: "close"; help: "Close scene   ·   Esc"
                onClicked: desk.scene.close()
            }
        }
        Rectangle {
            id: stage
            objectName: "sceneStage"
            Layout.fillWidth: true; Layout.fillHeight: true
            radius: 10; color: "#0e151a"; border.color: activeFocus ? "#3b5658" : S.divider
            clip: true; activeFocusOnTab: true
            Accessible.name: root.spatial ? "3D view. Use the arrows to orbit, plus or minus to zoom, Home to reset." +
                (root.layout ? " Space selects the next display. " + monitors.description : "") :
                "Mirrored still frame. Click an area to focus its depth."
            onWidthChanged: redraw.restart()
            onHeightChanged: redraw.restart()
            Keys.onPressed: event => {
                if (!root.spatial) return
                switch (event.key) {
                    case Qt.Key_Left: root.turn(root.yaw - 4, root.pitch); break
                    case Qt.Key_Right: root.turn(root.yaw + 4, root.pitch); break
                    case Qt.Key_Up: root.turn(root.yaw, root.pitch + 3); break
                    case Qt.Key_Down: root.turn(root.yaw, root.pitch - 3); break
                    case Qt.Key_Equal:
                    case Qt.Key_Plus: root.magnify(0.1); break
                    case Qt.Key_Minus: root.magnify(-0.1); break
                    case Qt.Key_Home: root.reset(); break
                    case Qt.Key_Space:
                        if (!root.layout) return
                        monitors.cycle()
                        break
                    default: return
                }
                event.accepted = true
            }
            Canvas {
                anchors.fill: parent; anchors.margins: 2
                onWidthChanged: requestPaint()
                onHeightChanged: requestPaint()
                onPaint: {
                    if (width < 2 || height < 2) return
                    const c = getContext("2d")
                    c.clearRect(0, 0, width, height)
                    const r = Math.max(width, height) * 0.61
                    const light = c.createRadialGradient(width/2, height/2, 0, width/2, height/2, r)
                    light.addColorStop(0, "#21403f")
                    light.addColorStop(1, "rgba(16,32,43,0)")
                    c.fillStyle = light
                    c.fillRect(0, 0, width, height)
                    c.fillStyle = "rgba(163,228,223,0.18)"
                    for (let x = 13; x < width; x += 22)
                        for (let y = 13; y < height; y += 22)
                            c.fillRect(x, y, 1.25, 1.25)
                }
            }
            Image {
                id: picture
                objectName: "sceneImage"
                anchors.fill: parent; anchors.margins: 2
                cache: false; fillMode: Image.PreserveAspectFit
                source: root.visible && root.scene.frame ? "image://session/scene/" + root.scene.frame : ""
            }
            Item {
                id: surface
                width: picture.paintedWidth; height: picture.paintedHeight
                anchors.centerIn: parent
                SceneDisplays {
                    id: monitors
                    objectName: "sceneDisplays"
                    visible: root.layout && !!root.scene.frame
                    anchors.fill: parent
                    shell: root.shell; quads: root.scene.quads
                    mouse: pointer
                }
                Repeater {
                    model: !root.spatial ? root.scene.anchors : []
                    Rectangle {
                        required property var modelData
                        x: surface.width * modelData.x - width / 2
                        y: surface.height * modelData.y - height / 2
                        width: 13; height: 13; radius: 7
                        color: "#60101a20"; border.width: 2; border.color: S.text
                        Rectangle { anchors.centerIn: parent; width: 4; height: 4; radius: 2; color: S.accent }
                    }
                }
                MouseArea {
                    id: pointer
                    anchors.fill: parent
                    enabled: !!root.scene.frame && !root.working && !root.playing
                    hoverEnabled: true
                    cursorShape: root.spatial ? pressed ? Qt.ClosedHandCursor : Qt.OpenHandCursor : Qt.CrossCursor
                    property point start
                    property point angles
                    property bool dragged: false
                    onPressed: event => {
                        stage.forceActiveFocus()
                        start = Qt.point(event.x, event.y)
                        angles = Qt.point(root.yaw, root.pitch)
                        dragged = false
                    }
                    onPositionChanged: event => {
                        if (!pressed || !root.spatial) return
                        const dx = event.x - start.x, dy = event.y - start.y
                        if (!dragged && Math.hypot(dx, dy) < 4) return
                        dragged = true
                        root.turn(angles.x - dx * 90 / width, angles.y + dy * 60 / height)
                    }
                    onClicked: event => {
                        if (dragged) return
                        if (root.layout) monitors.pin()
                        else desk.scene.pick(event.x / width, event.y / height)
                    }
                    onWheel: event => {
                        if (root.spatial) root.magnify(event.angleDelta.y / 1200)
                    }
                }
            }
            ColumnLayout {
                visible: !root.scene.frame
                anchors.centerIn: parent; width: Math.min(parent.width - 35, 410)
                spacing: 12
                BusyIndicator {
                    Layout.alignment: Qt.AlignHCenter
                    visible: !root.scene.problem; running: visible
                    implicitWidth: 32; implicitHeight: 32
                }
                Copy {
                    objectName: "sceneProgress"
                    Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap; color: root.scene.problem ? S.red : S.sub
                    text: root.scene.problem || (root.layout ? "Building display layout…" :
                        root.scene.phase === "loading" ? "Loading the depth model…" :
                        root.scene.phase === "camera" ? "Waiting for a frame…" : "Estimating relative depth…")
                }
                ActionButton {
                    objectName: "sceneRetry"
                    visible: !!root.scene.problem; small: true; Layout.alignment: Qt.AlignHCenter
                    text: "Try again"; glyph: "refresh"
                    onClicked: { desk.scene.refresh(); redraw.restart() }
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 7
            Copy {
                objectName: "sceneHint"
                Layout.fillWidth: true; size: 13; color: S.sub
                wrapMode: Text.Wrap; maximumLineCount: 2
                text: root.shell.msg.kind === "error" ? root.shell.feedback :
                    root.playing ? "Live depth  ·  Pause to inspect a frame." :
                    root.working && root.scene.frame ? "Updating depth…" :
                    root.layout ? monitors.description || (root.scene.following ?
                        "Move your head to orbit. Drag to stop." : root.compact ?
                        "Drag to orbit." : "Drag to orbit. Select a display for details.") :
                    root.selected ? "Focus  ·  " + (root.scene.focus < 0.33 ? "Far" : root.scene.focus > 0.67 ? "Near" : "Middle") + " layer" :
                    root.spatial ? "Drag to orbit. Click a layer to focus." :
                    "Still frame  ·  Click a layer to focus."
            }
            Repeater {
                model: !root.layout && !root.spatial && !root.playing ? root.scene.anchors : []
                ActionButton {
                    required property var modelData
                    objectName: "focus-" + modelData.label
                    text: modelData.label; small: true; quiet: true
                    enabled: !root.scene.phase
                    selected: Math.abs(root.scene.focus - modelData.near) < 0.001
                    onClicked: desk.scene.focusAt(modelData.near)
                }
            }
            ActionButton {
                objectName: "clearSceneFocus"
                visible: root.selected && !root.playing; small: true; glyph: "undo"
                enabled: !root.scene.phase
                text: "All depths"
                onClicked: desk.scene.focusAt(-1)
            }
            RowLayout {
                visible: root.mode === "depth"
                spacing: 6
                Copy { text: "Far"; size: 12; color: S.sub }
                Rectangle {
                    width: root.compact ? 76 : 120; height: 7; radius: 3
                    gradient: Gradient {
                        orientation: Gradient.Horizontal
                        GradientStop { position: 0; color: "#252053" }
                        GradientStop { position: 0.25; color: "#4653a6" }
                        GradientStop { position: 0.5; color: "#1c9da8" }
                        GradientStop { position: 0.75; color: "#8be9c3" }
                        GradientStop { position: 1; color: "#ffcf7c" }
                    }
                    Rectangle {
                        visible: root.selected; width: 3; height: 15; radius: 1
                        anchors.verticalCenter: parent.verticalCenter
                        x: root.scene.focus * parent.width - width / 2; color: S.text
                    }
                }
                Copy { text: "Near"; size: 12; color: S.sub }
            }
            RowLayout {
                visible: root.spatial; spacing: 2
                Copy {
                    visible: !root.compact && root.mode === "splats" && root.scene.count > 0
                    text: Math.round(root.scene.count / 1000) + "k splats"
                    size: 12; color: S.dim
                    Layout.rightMargin: 9
                }
                ActionButton { objectName: "sceneOut"; glyph: "minus"; small: true; quiet: true; help: "Zoom out"; enabled: root.zoom > 0.75; onClicked: root.magnify(-0.1) }
                Copy { text: Math.round(root.zoom * 100) + "%"; size: 13; Layout.minimumWidth: 40; horizontalAlignment: Text.AlignHCenter }
                ActionButton { objectName: "sceneIn"; glyph: "plus"; small: true; quiet: true; help: "Zoom in"; enabled: root.zoom < 2.5; onClicked: root.magnify(0.1) }
                ActionButton { objectName: "sceneReset"; glyph: "undo"; text: root.compact ? "" : "Reset"; small: true; quiet: true; help: "Reset view   ·   Home"; onClicked: root.reset() }
            }
        }
    }
}
