import QtQuick
import "Style.js" as S

Item {
    id: root
    property string status: "aim"
    property real progress: 0
    property bool highContrast: false
    readonly property bool holding: status === "hold"
    readonly property bool lost: status === "lost"
    readonly property color tint: lost ? S.red : holding ? S.accent : S.amber
    height: width

    // Keep the center fixed. Open brackets indicate aiming, a continuous
    // track indicates sampling and a broken red cross indicates lost tracking.
    Rectangle {
        visible: !root.highContrast
        anchors.fill: parent
        radius: width / 2
        color: Qt.alpha(root.tint, 0.09)
    }
    Rectangle {
        visible: !root.highContrast
        anchors.centerIn: parent
        width: parent.width * 0.58; height: width; radius: width / 2
        color: Qt.alpha(root.tint, 0.14)
    }
    Canvas {
        id: ring
        anchors.fill: parent
        property real fraction: root.progress
        property string status: root.status
        onFractionChanged: requestPaint()
        onStatusChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onVisibleChanged: if (visible) requestPaint()
        onPaint: {
            const ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            const c = width / 2, r = width * 0.40, q = Math.PI / 2
            ctx.lineCap = "round"
            const stroke = Math.max(root.highContrast ? 2.6 : 2, width * 0.045)
            function draw() {
                if (root.highContrast) {
                    ctx.strokeStyle = S.ink
                    ctx.lineWidth = stroke + 3
                    ctx.stroke()
                }
                ctx.strokeStyle = root.tint
                ctx.lineWidth = stroke
                ctx.stroke()
            }
            function arc(start, end) {
                ctx.beginPath()
                ctx.arc(c, c, r, start, end)
                draw()
            }
            if (root.lost) {
                for (let i = 0; i < 4; i++) {
                    const x = Math.cos(q * (i + 0.5)), y = Math.sin(q * (i + 0.5))
                    ctx.beginPath()
                    ctx.moveTo(c + x * r * 0.55, c + y * r * 0.55)
                    ctx.lineTo(c + x * r, c + y * r)
                    draw()
                }
            } else if (root.holding) {
                ctx.globalAlpha = root.highContrast ? 0.38 : 0.26
                arc(0, 4 * q)
                ctx.globalAlpha = 1
                if (fraction > 0) arc(-q, q * (4 * fraction - 1))
            } else {
                for (let i = 0; i < 4; i++) {
                    const a = q * i, span = 0.32 + 0.39 * fraction
                    arc(a - span, a + span)
                }
            }
        }
    }
    Rectangle {
        anchors.centerIn: parent
        width: root.highContrast ? Math.max(5, parent.width * 0.18) : Math.max(8, parent.width * 0.24)
        height: width; radius: width / 2
        border.width: root.highContrast ? 1 : 0
        border.color: S.ink
        color: root.tint
        Rectangle {
            anchors.centerIn: parent
            width: parent.width * 0.34; height: width; radius: width / 2
            color: S.ink
        }
    }
}
