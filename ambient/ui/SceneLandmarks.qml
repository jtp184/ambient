import QtQuick
import "Style.js" as S

// Coordinates come from the same exposure, depth buffer and camera as the
// rendered image. Null joints are outside the frame or behind another surface.
Canvas {
    id: root
    objectName: "sceneLandmarks"
    required property var tracks
    onTracksChanged: requestPaint()
    onVisibleChanged: if (visible) requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()

    function eyes(c, points) {
        const a = points[0], b = points[1]
        const span = a && b ? Math.hypot(a[0] - b[0], a[1] - b[1]) : 25
        const radius = Math.max(6, Math.min(26, span * 0.3))
        for (const p of points) {
            if (!p) continue
            for (const backing of [true, false]) {
                c.lineWidth = backing ? 4 : 2
                c.strokeStyle = backing ? S.ink : S.accent
                for (const start of [-0.85, Math.PI - 0.85]) {
                    c.beginPath()
                    c.arc(p[0], p[1], radius, start, start + 1.7)
                    c.stroke()
                }
            }
        }
    }
    function hand(c, points) {
        for (const backing of [true, false]) {
            c.lineWidth = backing ? 4 : 1.8
            c.strokeStyle = backing ? S.ink : S.accent
            for (const chain of S.handChains) {
                c.beginPath()
                let connected = false
                for (const index of chain) {
                    const p = points[index]
                    if (p) {
                        if (connected) c.lineTo(p[0], p[1])
                        else c.moveTo(p[0], p[1])
                    }
                    connected = !!p
                }
                c.stroke()
            }
        }
        for (let i = 0; i < points.length; i++) {
            const p = points[i]
            if (!p) continue
            const tip = i > 0 && i % 4 === 0
            c.beginPath()
            c.arc(p[0], p[1], tip ? 4.5 : 2.5, 0, 2 * Math.PI)
            c.fillStyle = tip ? S.fingertips[i / 4 - 1] : S.text
            c.fill()
            c.lineWidth = 1.5; c.strokeStyle = S.ink
            c.stroke()
        }
    }
    onPaint: {
        const c = getContext("2d")
        c.reset()
        c.lineCap = "round"; c.lineJoin = "round"
        for (const track of tracks) {
            const points = track.points.map(p => p ? [p[0] * width, p[1] * height] : null)
            if (track.kind === "eyes") eyes(c, points)
            else hand(c, points)
        }
    }
}
