import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "Style.js" as S

Rectangle {
    id: root
    required property var shell
    property real leading: 0
    readonly property var scene: desk.scene.state
    readonly property bool workspace: scene.source === "camera"
    readonly property bool frozen: scene.source === "hands" && desk.hands.preview.captured
    readonly property bool compact: width < 750 || height < 420
    readonly property bool spatial: mode === "splats"
    readonly property bool selected: scene.focus >= 0
    readonly property bool downloading: shell.prefs.download === "depth"
    readonly property bool hasModel: shell.prefs.models.depth === "ready"
    readonly property bool setup: !shell.camera || !hasModel
    property string mode: "splats"
    property real yaw: -3
    property real pitch: 1.5
    property real zoom: 1
    radius: 16; color: "#141b20"; border.color: S.line
    clip: true

    function reset() {
        yaw = 0; pitch = 0; zoom = 1
        redraw.restart()
    }
    function turn(x, y) {
        yaw = Math.max(-19, Math.min(19, x))
        pitch = Math.max(-14, Math.min(14, y))
        if (!redraw.running) redraw.start()
    }
    function magnify(step) {
        zoom = Math.max(0.75, Math.min(2.5, Math.round((zoom + step) * 100) / 100))
        redraw.restart()
    }
    Component.onCompleted: {
        redraw.restart()
        stage.forceActiveFocus()
    }
    onModeChanged: redraw.restart()
    Timer {
        id: redraw
        readonly property bool moving: pointer.pressed && pointer.dragged
        interval: moving ? 32 : 0
        onTriggered: {
            if (!root.visible) return
            // Bound both the convolution and the image transfer while
            // dragging. Release always renders the final pose at full size.
            const scale = moving ? Math.min(1, 480 / stage.width, 320 / stage.height) : 1
            desk.scene.configure(root.mode, stage.width * scale, stage.height * scale,
                                 root.yaw, root.pitch, root.zoom)
        }
    }

    ColumnLayout {
        anchors.fill: parent; anchors.margins: 12
        spacing: root.compact ? 7 : 12
        RowLayout {
            Layout.fillWidth: true; spacing: 5
            // In Workspace the same toggle stays above both views.
            Item { visible: root.workspace; Layout.preferredWidth: root.leading; Layout.preferredHeight: 35 }
            ActionButton {
                objectName: "backToMirror"
                visible: !root.workspace
                small: true; glyph: "back"
                text: root.scene.source === "hands" ? root.frozen ? "Pose" : "Hands" : "Gaze"
                help: "Return to the mirror   ·   Esc"
                onClicked: desk.scene.close()
            }
            Item { Layout.fillWidth: true }
            RowLayout {
                visible: !root.setup && !root.scene.problem
                spacing: 1
                Repeater {
                    model: ["splats", "depth", "color"]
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
            Item { Layout.fillWidth: true }
            ActionButton {
                id: markers
                objectName: "sceneMarkers"
                visible: !!root.scene.frame
                small: true; quiet: true; checkable: true; checked: true; selected: checked
                glyph: "target"; text: root.width > 790 ? "Markers" : ""
                help: checked ? "Hide eye and hand markers" : "Show detected eyes and hands"
            }
            ActionButton {
                objectName: "sceneRefresh"
                visible: !root.frozen && !!root.scene.frame && !root.scene.live
                small: true; enabled: !root.scene.phase; glyph: "refresh"
                text: root.compact ? "" : "New frame"
                help: "Reconstruct a new frame and clear focus"
                onClicked: desk.scene.refresh()
            }
            ActionButton {
                objectName: "sceneLive"
                Layout.preferredWidth: 94
                visible: !root.frozen && !!root.scene.frame
                small: true; glyph: root.scene.live ? "pause" : "play"
                text: root.scene.live ? "Pause" : "Live"
                help: root.scene.live ? "Freeze the displayed frame   ·   Space" :
                    "Refresh the camera scene continuously   ·   Space"
                onClicked: desk.scene.setLive(!root.scene.live)
            }
        }
        Rectangle {
            id: stage
            objectName: "sceneStage"
            Layout.fillWidth: true; Layout.fillHeight: true
            radius: 10; color: "#0e151a"; border.color: activeFocus ? "#3b5658" : S.divider
            clip: true; activeFocusOnTab: true
            Accessible.name: root.spatial ?
                "3D camera scene. Arrows orbit, plus and minus zoom, Home faces the camera." :
                "Mirrored camera frame. Click an area to focus its depth."
            onWidthChanged: redraw.restart()
            onHeightChanged: redraw.restart()
            Keys.onPressed: event => {
                if (!root.scene.frame) return
                if (event.key === Qt.Key_Space && !root.frozen) {
                    if (!event.isAutoRepeat) desk.scene.setLive(!root.scene.live)
                    event.accepted = true
                    return
                }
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
                    light.addColorStop(0, "#1c3637")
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
            SceneLandmarks {
                anchors.centerIn: parent
                width: picture.paintedWidth; height: picture.paintedHeight
                visible: markers.checked && !!root.scene.frame && tracks.length > 0
                tracks: root.scene.anchors
            }
            MouseArea {
                id: pointer
                anchors.fill: parent
                enabled: !!root.scene.frame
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
                onReleased: if (dragged) redraw.restart()
                onCanceled: if (dragged) redraw.restart()
                onClicked: event => {
                    if (dragged) return
                    desk.scene.pick((event.x - width / 2) / picture.paintedWidth + 0.5,
                                    (event.y - height / 2) / picture.paintedHeight + 0.5)
                }
                onWheel: event => {
                    if (root.spatial) root.magnify(event.angleDelta.y / 1200)
                }
            }
            ColumnLayout {
                visible: root.setup
                anchors.centerIn: parent; width: Math.min(parent.width - 30, 430)
                spacing: stage.height < 200 ? 6 : 13
                Glyph {
                    visible: stage.height > 225; name: "scene"; width: 32; color: S.accent
                    Layout.alignment: Qt.AlignHCenter
                }
                Copy {
                    objectName: "sceneSetup"
                    Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                    strong: true; size: root.compact ? 17 : 19
                    text: "See your camera view in 3D"
                }
                Copy {
                    Layout.fillWidth: true; horizontalAlignment: Text.AlignHCenter
                    wrapMode: Text.Wrap; color: S.sub
                    text: root.shell.msg.kind === "error" ? root.shell.feedback :
                        root.downloading ? "Getting depth model   ·   " + root.shell.prefs.progress :
                        !root.hasModel ? "The local depth model turns the full camera image into 3D Gaussian splats. Frames stay in memory." :
                        root.shell.busy ? "Starting camera…" : root.shell.cameraStep.detail ||
                        "Start the camera to see the full mirrored frame. Gaze calibration is optional."
                }
                RowLayout {
                    Layout.alignment: Qt.AlignHCenter
                    ActionButton {
                        objectName: "sceneGetModel"
                        visible: !root.hasModel
                        enabled: !root.shell.prefs.download || root.downloading
                        small: true; primary: !root.downloading
                        glyph: root.downloading ? "close" : "download"
                        text: root.downloading ? "Cancel" : S.needsReview(root.shell.prefs.models.depth) ?
                            "Check depth model" : "Get depth model"
                        onClicked: root.shell.inspectDepth("camera")
                    }
                    ActionButton {
                        objectName: "sceneStartCamera"
                        visible: !root.shell.camera && !root.shell.busy
                        enabled: root.shell.canTakeStep
                        small: true; primary: root.hasModel
                        glyph: root.shell.cameraStep.glyph; text: root.shell.cameraStep.button
                        onClicked: root.shell.cameraAction()
                    }
                }
            }
            ColumnLayout {
                visible: !root.setup && !root.scene.frame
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
                    text: root.scene.problem || (root.scene.phase === "loading" ? "Loading the depth model…" :
                        root.scene.phase === "camera" ? "Waiting for a frame…" : "Building the camera scene…")
                }
                ActionButton {
                    objectName: "sceneRetry"
                    visible: !!root.scene.problem; small: true; Layout.alignment: Qt.AlignHCenter
                    text: "Try again"; glyph: "refresh"
                    onClicked: desk.scene.refresh()
                }
            }
        }
        RowLayout {
            visible: !root.setup && !root.scene.problem
            enabled: !!root.scene.frame
            opacity: enabled ? 1 : 0
            Layout.preferredHeight: 35
            Layout.fillWidth: true; spacing: 7
            Rectangle {
                width: 7; height: 7; radius: 4
                color: root.scene.live ? S.accent : S.amber
            }
            Copy {
                objectName: "sceneHint"
                Layout.fillWidth: true; Layout.minimumWidth: 0
                size: 13; color: S.sub
                readonly property bool brief: root.compact && root.scene.anchors.length > 1
                readonly property string band: root.scene.focus < 0.33 ? "Far" : root.scene.focus > 0.67 ? "Near" : "Middle"
                text: root.selected ? (brief ? band : "Focus  ·  " + band + " layer") :
                    (root.frozen ? "Captured pose" : root.scene.live ? "Live" : "Paused") +
                    (brief ? "" : root.spatial ? "  ·  Drag to orbit" : "  ·  Click to focus")
            }
            Repeater {
                // Keep the buttons alive across live updates and pointer presses.
                model: root.scene.anchors.length
                ActionButton {
                    required property int index
                    readonly property var modelData: root.scene.anchors[index] || {}
                    visible: modelData.near != null
                    objectName: "focus-" + modelData.label
                    text: modelData.label || ""; small: true; quiet: true
                    selected: Math.abs(root.scene.focus - modelData.near) < 0.001
                    help: "Pause and focus at this depth"
                    onClicked: desk.scene.focusAt(modelData.near)
                }
            }
            ActionButton {
                objectName: "clearSceneFocus"
                visible: root.selected; small: true; glyph: "undo"
                text: root.compact ? "" : "All depths"
                help: "Show all depths"
                onClicked: desk.scene.focusAt(-1)
            }
            RowLayout {
                visible: root.mode === "depth"
                spacing: 6
                Copy { text: "Far"; size: 12; color: S.sub }
                Rectangle {
                    width: root.compact ? 60 : 120; height: 7; radius: 3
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
                    visible: root.width > 820 && root.scene.count > 0 && root.scene.anchors.length < 2
                    text: Math.round(root.scene.count / 1000) + "k splats"
                    size: 12; color: S.dim; Layout.rightMargin: 9
                }
                ActionButton { objectName: "sceneOut"; glyph: "minus"; small: true; quiet: true; help: "Zoom out"; enabled: root.zoom > 0.75; onClicked: root.magnify(-0.1) }
                Copy { text: Math.round(root.zoom * 100) + "%"; size: 13; Layout.minimumWidth: 40; horizontalAlignment: Text.AlignHCenter }
                ActionButton { objectName: "sceneIn"; glyph: "plus"; small: true; quiet: true; help: "Zoom in"; enabled: root.zoom < 2.5; onClicked: root.magnify(0.1) }
                ActionButton { objectName: "sceneReset"; glyph: "undo"; text: root.compact ? "" : "Front"; small: true; quiet: true; help: "Face the camera and reset zoom   ·   Home"; onClicked: root.reset() }
            }
        }
    }
}
