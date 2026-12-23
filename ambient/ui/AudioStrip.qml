import QtQuick
import "Style.js" as S

Item {
    id: strip
    required property var audio
    property color color: S.accent
    property real playhead: 0
    readonly property bool playing: audio.kind === "reading" && audio.peaks.length > 0
    readonly property int part: playing ? audio.index : -1
    onPartChanged: {
        position.stop()
        playhead = 0
        if (playing) {
            position.duration = audio.duration
            position.start()
        }
    }
    NumberAnimation { id: position; target: strip; property: "playhead"; from: 0; to: 1 }
    Row {
        visible: strip.playing
        anchors.fill: parent
        spacing: 0
        Repeater {
            model: strip.audio.peaks
            Item {
                required property int index
                required property real modelData
                width: strip.width / 80
                height: strip.height
                Rectangle {
                    anchors.centerIn: parent
                    width: Math.max(1, parent.width * 0.57)
                    height: Math.max(3, parent.modelData * parent.height)
                    radius: width / 2
                    color: strip.color
                    opacity: (parent.index + 0.5)/80 <= strip.playhead ? 1 : 0.28
                }
            }
        }
    }
    // Quiet contour lines give way to the actual envelope during a read.
    Canvas {
        id: idle
        anchors.fill: parent
        visible: !strip.playing
        readonly property color tint: strip.color
        onTintChanged: requestPaint()
        onVisibleChanged: if (visible) requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        onPaint: {
            if (width < 1 || height < 1) return
            const ctx = getContext("2d")
            ctx.clearRect(0, 0, width, height)
            ctx.strokeStyle = tint
            for (let j = 0; j < 16; ++j) {
                const f = j / 15
                ctx.globalAlpha = 0.18 + f * 0.7
                ctx.lineWidth = 0.7 + 0.5 * f
                ctx.beginPath()
                for (let i = 0; i <= 168; ++i) {
                    const t = i / 168
                    const a = Math.sin(Math.PI * t)
                    const wave = Math.sin(16*t - 4*f) * Math.cos(5*t + 2.7*f)
                    ctx.lineTo(width*t, height * (0.5 + a * (0.38 * wave + (f-0.5)*0.18)))
                }
                ctx.stroke()
            }
        }
    }
}
