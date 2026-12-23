import QtQuick
import "Style.js" as S

Rectangle {
    id: root
    required property var result
    readonly property var points: result.trace || []
    readonly property int margin: Math.max(60, (result.high - result.low || 0) * 0.18)
    readonly property int topHz: Math.ceil(((result.high || 0) + margin) / 25) * 25
    readonly property int bottomHz: Math.max(0, Math.floor(((result.low || 0) - margin) / 25) * 25)
    implicitHeight: 148
    color: "#10191c"
    radius: 10
    border.color: "#2d4042"
    Accessible.role: Accessible.Graphic
    Accessible.name: points.length ? "Pitch over time. " + result.low + " to " + result.high +
        " hertz in " + result.duration + " milliseconds. " + S.tune(result.pattern) : "No pitch detected"

    Repeater {
        model: 3
        Row {
            required property int index
            readonly property int hz: Math.round(root.topHz + (root.bottomHz - root.topHz) * index / 2)
            x: 14
            y: Math.round(20 + (root.height - 40) * index/2 - height/2)
            spacing: 10
            Copy {
                width: 55; size: 11; color: S.dim
                text: root.points.length ? hz + " Hz" : ["High", "", "Low"][index]
            }
            Rectangle {
                anchors.verticalCenter: parent.verticalCenter
                width: root.width - 98; height: 1
                color: "#233337"
            }
        }
    }
    Canvas {
        id: graph
        anchors.fill: parent
        anchors.leftMargin: 83; anchors.rightMargin: 23
        anchors.topMargin: 20; anchors.bottomMargin: 20
        antialiasing: true
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onVisibleChanged: if (visible) requestPaint()
        onPaint: {
            const ctx = getContext("2d")
            ctx.reset()
            const values = root.points
            if (!values.length) return
            const dx = (width - 14) / Math.max(8, values.length - 1)
            const dy = height / Math.max(1, root.topHz - root.bottomHz)
            ctx.lineJoin = "round"
            ctx.lineCap = "round"
            ctx.lineWidth = 3
            ctx.strokeStyle = S.accent
            ctx.beginPath()
            for (let i=0; i<values.length; i++) {
                if (!values[i]) continue
                const x = 7 + i*dx
                const y = (root.topHz - values[i])*dy
                if (!i || !values[i-1]) ctx.moveTo(x, y)
                else ctx.lineTo(x,y)
            }
            ctx.stroke()
            for (let i=0; i<values.length; i++) {
                if (!values[i] || (values[i-1] && values[i+1])) continue
                ctx.beginPath()
                ctx.arc(7 + i*dx, (root.topHz - values[i])*dy, 4.5, 0, Math.PI*2)
                ctx.fillStyle = values[i+1] ? "#10191c" : S.accent
                ctx.fill()
                ctx.lineWidth = 2
                ctx.stroke()
            }
        }
    }
    onPointsChanged: graph.requestPaint()
    Copy {
        visible: !root.points.length
        anchors.centerIn: parent
        width: parent.width - 142
        wrapMode: Text.Wrap
        horizontalAlignment: Text.AlignHCenter
        text: root.result.error || "Waiting for a clear note"
        color: root.result.error ? S.amber : S.sub
    }
}
