import QtQuick
import "Style.js" as S

// Project checks and the reticle without changing desktop coordinates.
Item {
    id: root
    required property var shell
    required property var quads
    required property var mouse
    readonly property var marker: shell.live.marker
    property string pinned: ""
    readonly property string hovered: {
        if (!visible || !mouse.containsMouse || !width || !height) return ""
        const x = mouse.mouseX / width, y = mouse.mouseY / height
        for (const name in quads) {
            const q = quads[name]
            const p = [q[0], q[1], q[3], q[2]]
            if (p.every((a, i) => {
                const b = p[(i + 1) % 4]
                return (b[0]-a[0])*(y-a[1]) >= (b[1]-a[1])*(x-a[0])
            })) return name
        }
        return ""
    }
    readonly property var screen: shell.prefs.screens.find(s =>
        s.name === (pinned || hovered || marker.screen))
    readonly property var chosen: screen && quads[screen.name]
    readonly property var check: screen && (shell.camera ? shell.prefs.accuracy : shell.prefs.idleAccuracy)
        .find(a => a.name === screen.name)
    readonly property var targets: check && (pinned || hovered) ? check.targets : []
    readonly property string description: !screen ? "" : S.label(screen.label) + "  ·  " +
        screen.width + " × " + screen.height + (check ? "  ·  " + check.grade + "  ·  " +
        check.hits + "/" + check.total + " hits  ·  " + check.median + " px median" : "")
    onVisibleChanged: if (!visible) pinned = ""
    function pin() { pinned = pinned === hovered ? "" : hovered }
    function cycle() {
        const names = shell.prefs.screens.map(s => s.name)
        pinned = names[names.indexOf(pinned) + 1] || ""
    }
    function project(q, u, v) {
        if (!q) return Qt.point(0, 0)
        // Interpolate in camera space, then divide by the interpolated Z.
        const weights = [(1-u)*(1-v), u*(1-v), (1-u)*v, u*v]
        let x = 0, y = 0, z = 0
        for (let i = 0; i < 4; ++i) {
            const w = weights[i] * q[i][2]
            z += w
            x += w * q[i][0]
            y += w * q[i][1]
        }
        return Qt.point(width * x / z, height * y / z)
    }
    Canvas {
        id: outline
        anchors.fill: parent
        readonly property var corners: root.chosen
        readonly property var targets: root.targets
        onCornersChanged: requestPaint()
        onTargetsChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            const c = getContext("2d")
            c.clearRect(0, 0, width, height)
            if (!corners) return
            c.strokeStyle = S.accent; c.lineWidth = 2
            c.beginPath()
            c.moveTo(corners[0][0] * width, corners[0][1] * height)
            for (const i of [1, 3, 2]) c.lineTo(corners[i][0] * width, corners[i][1] * height)
            c.closePath()
            if (targets.length) {
                c.fillStyle = "rgba(7,20,25,0.62)"
                c.fill()
            }
            c.stroke()
            // Same target ring, estimate dot and miss color as CalibrationPlot.
            for (const t of targets) {
                const a = root.project(corners, t.u, t.v)
                const b = root.project(corners, Math.max(0, Math.min(1, t.x)), Math.max(0, Math.min(1, t.y)))
                c.strokeStyle = t.hit ? S.accent : S.amber
                c.beginPath()
                c.moveTo(a.x, a.y)
                c.lineTo(b.x, b.y)
                c.stroke()
                c.fillStyle = c.strokeStyle
                c.lineWidth = 1.5
                c.strokeStyle = S.sub
                c.beginPath()
                c.arc(a.x, a.y, 6, 0, Math.PI * 2)
                c.stroke()
                c.strokeStyle = S.ink
                c.beginPath()
                c.arc(b.x, b.y, 4, 0, Math.PI * 2)
                c.fill()
                c.stroke()
            }
        }
    }
    GazeRing {
        objectName: "sceneReticle"
        visible: !!quad && !!display
        readonly property var display: root.shell.prefs.screens.find(s => s.name === marker.screen)
        readonly property var quad: root.quads[marker.screen]
        marker: root.marker
        width: 28
        readonly property point center: !visible ? Qt.point(0, 0) : root.project(
            quad, (marker.x - display.x) / display.width, (marker.y - display.y) / display.height)
        x: center.x - width / 2; y: center.y - height / 2
    }
}
