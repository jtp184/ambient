import QtQuick
import QtQuick.Layouts
import "Style.js" as S

Rectangle {
    id: root
    required property var shell
    readonly property var screens: shell.prefs.screens
    readonly property var live: shell.live
    readonly property var marker: live.marker
    readonly property var saved: shell.prefs.idleAccuracy
    readonly property bool idle: saved.length > 0 && !shell.camera && !shell.busy && !shell.prefs.control
    property string inspecting: ""
    readonly property var selection: idle && saved.find(a => a.name === inspecting)
    onIdleChanged: if (!idle) inspecting = ""
    readonly property real originX: Math.min(...screens.map(d => d.x))
    readonly property real originY: Math.min(...screens.map(d => d.y))
    readonly property real wide: Math.max(...screens.map(d => d.x + d.width)) - originX
    readonly property real tall: Math.max(...screens.map(d => d.y + d.height)) - originY
    readonly property bool compact: height < 224
    readonly property real ratio: Math.min((width-84) / wide, (height-(compact ? 65 : 126)) / tall, width * (screens.length === 1 ? 0.56 : 0.9) / wide)
    radius: 16
    color: "#141b20"
    border.color: S.line
    clip: true
    Canvas {
        anchors.fill: parent
        anchors.margins: 2
        onPaint: {
            const c = getContext("2d")
            c.clearRect(0,0,width,height)
            const light = c.createRadialGradient(width/2, height/2, 0, width/2, height/2, width*0.53)
            light.addColorStop(0, "#1e3936")
            light.addColorStop(1, "rgba(20,27,32,0)")
            c.fillStyle = light
            c.fillRect(0,0,width,height)
            c.fillStyle = "rgba(160,214,213,0.15)"
            for(let x=12; x<width-6; x+=20)
                for(let y=12; y<height-6; y+=20)
                    c.fillRect(x,y,1.2,1.2)
        }
    }
    RowLayout {
        anchors.top: parent.top; anchors.left: parent.left; anchors.right: parent.right
        anchors.margins: root.compact ? 13 : 20
        spacing: 8
        Glyph { name: "display"; width: 17; color: S.sub; visible: !root.selection || root.width > 695 }
        Copy { visible: !root.selection || root.width > 695; text: root.screens.length === 1 ? "1 display" : root.screens.length + " displays"; size: 13; color: S.sub; strong: true }
        ActionButton {
            objectName: "workspaceScene"
            visible: root.shell.canInspect
            text: "3D scene"; glyph: "scene"; small: true
            help: "Explore your display layout in 3D without capturing the desktop"
            onClicked: desk.scene.open("desk")
        }
        Item { Layout.fillWidth: true }
        ActionButton {
            objectName: "workspaceTour"
            visible: !root.shell.touring && !root.shell.activeCapture && !root.selection
            text: "Setup tour"; small: true; quiet: true; glyph: "info"; tint: S.accent
            onClicked: root.shell.startTour()
        }
        Copy {
            objectName: "mapSummary"
            visible: root.idle
            Layout.minimumWidth: 0
            size: 13; color: root.selection ? S.accent : S.sub
            text: root.selection ? S.label(root.screens.find(s => s.name === root.inspecting)?.label || root.inspecting) + "   ·   " +
                root.selection.grade + "   ·   " + root.selection.hits + "/" + root.selection.total +
                " hits   ·   " + root.selection.median + " px median" : "Hover a display to see calibration"
        }
        Rectangle {
            visible: root.shell.camera
            width: 7; height: 7; radius: 4
            color: root.live.ready ? S.accent : S.amber
        }
        Copy {
            visible: root.shell.camera
            Layout.minimumWidth: 0
            text: root.shell.prefs.changingHands ? "Updating hands…" : root.live.status
            size: 13; color: root.live.ready ? S.accent : S.sub
        }
    }
    Item {
        id: layout
        anchors.centerIn: parent
        anchors.verticalCenterOffset: root.compact ? 0 : -3
        width: root.wide * root.ratio
        height: root.tall * root.ratio
        Repeater {
            model: root.screens
            delegate: Item {
                id: monitor
                required property var modelData
                objectName: "monitor-" + modelData.name
                readonly property bool here: root.marker.screen === modelData.name
                readonly property var check: (root.idle ? root.saved : root.shell.prefs.accuracy).find(a => a.name === modelData.name)
                readonly property bool inspecting: root.idle && !!check && (hover.hovered || activeFocus)
                activeFocusOnTab: root.idle && !!check
                Accessible.name: S.label(modelData.label) + (check ? ", " + check.grade + ", " + check.median + " pixels median" : "")
                onInspectingChanged: {
                    if (inspecting) root.inspecting = modelData.name
                    else if (root.inspecting === modelData.name) root.inspecting = ""
                }
                HoverHandler { id: hover; enabled: root.idle }
                x: (modelData.x - root.originX) * root.ratio
                y: (modelData.y - root.originY) * root.ratio
                width: modelData.width * root.ratio; height: modelData.height * root.ratio
                Rectangle {
                    id: frame
                    anchors.fill: parent
                    anchors.margins: 5
                    radius: 9
                    color: "#0d1216"
                    border.width: monitor.here || monitor.inspecting ? 2 : 1
                    border.color: monitor.here ? reticle.tint : monitor.inspecting ? S.accent : "#687e83"
                    Canvas {
                        anchors.fill: parent
                        anchors.margins: 5
                        onWidthChanged: requestPaint()
                        onHeightChanged: requestPaint()
                        onPaint: {
                            if (width < 1 || height < 1) return
                            const c = getContext("2d")
                            c.clearRect(0,0,width,height)
                            const offset = monitor.x / layout.width
                            const span = monitor.width / layout.width
                            const grad = c.createLinearGradient(0,0,width*.45,height)
                            grad.addColorStop(0, "#132b31")
                            grad.addColorStop(.52, "#24514f")
                            grad.addColorStop(1, "#0c242b")
                            c.fillStyle = grad
                            c.beginPath()
                            c.roundedRect(0,0,width,height,5,5)
                            c.fill()
                            c.save()
                            c.clip()
                            for (let i = 0; i < 40; i++) {
                                const t = i / 40
                                c.beginPath()
                                c.lineWidth = 1.2
                                for(let j = 0; j <= 160; j++){
                                    const p = j / 160
                                    const k = (offset + span * p) * 7
                                    const wave = 0.5 + 0.16 * Math.sin(k*1.2+t*4) + 0.075 * Math.cos(k*2.2-t*4) + 0.48 * t - 0.11
                                    if (!j) c.moveTo(0, height*wave)
                                    else c.lineTo(p*width, height*wave)
                                }
                                c.strokeStyle = "rgba(137,238,202," + (0.6 * (1-t) + .025) + ")"
                                c.stroke()
                            }
                            c.restore()
                        }
                    }
                    CalibrationPlot {
                        objectName: "savedMap-" + monitor.modelData.name
                        anchors.fill: parent; anchors.margins: 4
                        visible: root.idle && !!root.selection && !!monitor.check
                        result: monitor.check
                    }
                    GazeRing {
                        id: reticle
                        objectName: "mapReticle-" + monitor.modelData.name
                        visible: monitor.here
                        marker: root.marker
                        width: Math.max(20, Math.min(36, frame.height / 3, frame.width / 3))
                        x: ((marker.x || 0) - monitor.modelData.x) * root.ratio - width/2 - 5
                        y: ((marker.y || 0) - monitor.modelData.y) * root.ratio - height/2 - 5
                    }
                }
                readonly property bool below: !root.screens.some(d =>
                    d.name !== modelData.name && d.y >= modelData.y + modelData.height &&
                    d.x < modelData.x + modelData.width && d.x + d.width > modelData.x)
                Rectangle {
                    visible: monitor.below
                    anchors.top: frame.bottom; anchors.horizontalCenter: parent.horizontalCenter
                    width: 16; height: 7; color: "#4e6065"
                }
                Rectangle {
                    visible: monitor.below
                    anchors.top: frame.bottom; anchors.topMargin: 6; anchors.horizontalCenter: parent.horizontalCenter
                    width: Math.min(56, monitor.width*0.47); height: 3; radius: 1.5; color: "#768d90"
                }
                Column {
                    visible: monitor.below
                    anchors.horizontalCenter: parent.horizontalCenter
                    anchors.top: parent.bottom; anchors.topMargin: root.compact ? 9 : 13
                    width: Math.max(40, monitor.width-4)
                    spacing: 2
                    Copy {
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        text: S.label(monitor.modelData.label)
                        strong: true; size: 13; color: monitor.here ? S.accent : S.text
                    }
                    Copy {
                        width: parent.width
                        horizontalAlignment: Text.AlignHCenter
                        visible: !root.compact
                        text: monitor.check && (root.shell.camera || root.selection) && !root.shell.prefs.review ?
                            (monitor.width > 160 ? monitor.modelData.name + "   ·   " : "") + monitor.check.grade :
                            monitor.modelData.name + (monitor.width > 200 ? "   ·   " + monitor.modelData.width + " × " + monitor.modelData.height : "")
                        color: monitor.check && monitor.check.grade === "Preview" ? S.amber : S.dim; size: 12
                    }
                }
            }
        }
    }
}
