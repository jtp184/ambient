import QtQuick
import "Style.js" as S

Rectangle {
    id: root
    required property var result
    readonly property var points: result.trace || []
    readonly property var levels: result.levels || []
    readonly property bool volume: levels.length > 0 && levels.length === points.length
    readonly property int inset: height < 100 ? 12 : 19
    readonly property var releases: result.releases || []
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
        (volume ? ". Taller bars are louder. Gaps mark releases." : "") : "No pitch detected"

    Repeater {
        model: 3
        Row {
            required property int index
            readonly property int hz: Math.round(root.topHz + (root.bottomHz - root.topHz) * index / 2)
            x: 14
            y: Math.round(root.inset + (root.height - 2 * root.inset) * index/2 - height/2)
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
        objectName: "pitchBars"
        antialiasing: true
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onVisibleChanged: if (visible) requestPaint()
        onPaint: {
            const ctx = getContext("2d")
            ctx.reset()
            const values = root.points
            if (!values.length) return
            const dx = (width - 16) / Math.max(8, values.length - 1)
            const dy = (height - 2 * root.inset) / Math.max(1, root.topHz - root.bottomHz)
            const bar = Math.max(1, Math.min(8, dx * 0.65))
            const span = Math.min(30, 2 * root.inset - 6)
            const y = hz => root.inset + (root.topHz - hz) * dy
            const released = i => root.releases.length ? root.releases[i] : !values[i]
            ctx.lineCap = "round"
            let lastPitch = 0
            let quiet = 0
            for (let i = 0; i < values.length; ++i) {
                const x = 8 + i * dx
                const level = root.volume ? root.levels[i] : 0.65
                if (values[i]) {
                    lastPitch = values[i]
                    quiet = 0
                } else if (released(i)) {
                    // The detector needs two quiet observations. Leave real
                    // releases empty, bridge an isolated dropout with a dash.
                    quiet++
                    if (quiet > 1 || i === values.length - 1 || released(i + 1)) continue
                } else {
                    quiet = 0
                }
                if (!lastPitch) continue
                const center = y(lastPitch)
                // Pitch stays at the center of each bar. Its height and
                // brightness carry level even when the pitch stays constant.
                const length = values[i] ? 4 + span * level * level : 3
                ctx.strokeStyle = values[i] ? Qt.alpha(S.accent, 0.35 + 0.65 * level) : S.amber
                ctx.lineWidth = Math.min(bar, length * 0.8)
                const reach = (length - ctx.lineWidth) / 2
                ctx.beginPath()
                ctx.moveTo(x, center - reach)
                ctx.lineTo(x, center + reach)
                ctx.stroke()
                if (values[i] && values[i - 1]) {
                    ctx.lineWidth = 1.5
                    ctx.strokeStyle = S.accent
                    ctx.beginPath()
                    ctx.moveTo(x - dx, y(values[i - 1]))
                    ctx.lineTo(x, center)
                    ctx.stroke()
                }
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
