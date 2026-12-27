import QtQuick
import "Style.js" as S

Item {
    id: root
    property string status: "aim"
    property real progress: 0
    readonly property bool holding: status === "hold"
    readonly property bool lost: status === "lost"
    readonly property color tint: lost ? S.red : holding ? S.accent : S.amber
    height: width

    // Keep the center fixed. Open brackets indicate aiming, a continuous
    // track indicates sampling and a broken red cross indicates lost tracking.
    Rectangle {
        anchors.fill: parent
        radius: width / 2
        color: Qt.alpha(root.tint, 0.09)
    }
    Rectangle {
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
        onPaint: {
            const ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            const c = width / 2, r = width * 0.40, q = Math.PI / 2
            ctx.lineCap = "round"
            ctx.lineWidth = Math.max(2, width * 0.045)
            function arc(start, end) {
                ctx.beginPath()
                ctx.arc(c, c, r, start, end)
                ctx.stroke()
            }
            ctx.strokeStyle = root.tint
            if (root.lost) {
                for (let i = 0; i < 4; i++) {
                    const x = Math.cos(q * (i + 0.5)), y = Math.sin(q * (i + 0.5))
                    ctx.beginPath()
                    ctx.moveTo(c + x * r * 0.55, c + y * r * 0.55)
                    ctx.lineTo(c + x * r, c + y * r)
                    ctx.stroke()
                }
            } else if (root.holding) {
                ctx.globalAlpha = 0.26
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
        width: Math.max(8, parent.width * 0.24); height: width; radius: width / 2
        color: root.tint
        Rectangle {
            anchors.centerIn: parent
            width: parent.width * 0.34; height: width; radius: width / 2
            color: S.ink
        }
    }
}
