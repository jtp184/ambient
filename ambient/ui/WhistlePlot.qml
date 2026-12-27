import QtQuick
import "Style.js" as S

Rectangle {
    id: root
    required property var result
    readonly property var points: result.trace || []
    readonly property var levels: result.levels || []
    readonly property bool volume: levels.length > 0 && levels.length === points.length
    readonly property int inset: height < 100 ? 12 : 19
    readonly property int strip: volume ? 22 : 0
    readonly property int margin: Math.max(60, (result.high - result.low || 0) * 0.18)
    readonly property int topHz: Math.ceil(((result.high || 0) + margin) / 25) * 25
    readonly property int bottomHz: Math.max(0, Math.floor(((result.low || 0) - margin) / 25) * 25)
    implicitHeight: 148
    color: "#10191c"
    radius: 10
    border.color: "#2d4042"
    Accessible.role: Accessible.Graphic
    Accessible.name: points.length ? "Pitch over time. " + result.low + " to " + result.high +
        " hertz in " + result.duration + " milliseconds. " + S.tune(result.pattern) +
        (volume ? ". Brighter sections are louder." : "") : "No pitch detected"

    Repeater {
        model: 3
        Row {
            required property int index
            readonly property int hz: Math.round(root.topHz + (root.bottomHz - root.topHz) * index / 2)
            x: 14
            y: Math.round(root.inset + (root.height - root.strip - 2 * root.inset) * index/2 - height/2)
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
    Copy {
        visible: root.volume
        x: 14; y: parent.height - 16 - height/2
        text: "Volume"; size: 11; color: S.sub
    }
    Canvas {
        id: graph
        anchors.fill: parent
        anchors.leftMargin: 83; anchors.rightMargin: 23
        anchors.topMargin: root.inset; anchors.bottomMargin: 8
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
            const dy = (height + 8 - root.inset - root.strip) / Math.max(1, root.topHz - root.bottomHz)
            let pitchColor = S.accent
            if (root.volume) {
                // Keep the level strip continuous where pitch drops out.
                // A dark break is silence. A glow in a gap is still audible.
                const end = 7 + Math.max(1, values.length - 1) * dx
                const levelColor = ctx.createLinearGradient(7, 0, end, 0)
                pitchColor = ctx.createLinearGradient(7, 0, end, 0)
                for (let i = 0; i < values.length; ++i) {
                    const t = i / Math.max(1, values.length - 1)
                    const v = root.levels[i]
                    levelColor.addColorStop(t, Qt.alpha(S.accent, v))
                    pitchColor.addColorStop(t, Qt.alpha(S.accent, 0.33 + 0.67*v))
                }
                ctx.fillStyle = "#223134"
                ctx.fillRect(7, height-12, width-14, 8)
                ctx.fillStyle = levelColor
                ctx.fillRect(7, height-12, end-7, 8)
            }
            ctx.lineJoin = "round"
            ctx.lineCap = "round"
            ctx.lineWidth = 3
            ctx.strokeStyle = pitchColor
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
                ctx.fillStyle = values[i+1] ? "#10191c" : pitchColor
                ctx.fill()
                ctx.lineWidth = 2
                ctx.stroke()
            }
        }
    }
    onResultChanged: graph.requestPaint()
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
