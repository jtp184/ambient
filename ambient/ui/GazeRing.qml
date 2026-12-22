import QtQuick
import "Style.js" as S

// A gap means wait. Closing the ring never implies a click.
// Keep the middle clear, including under the X11 annular window mask.
Canvas {
    id: ring
    property bool settled: false
    width: 38; height: 38
    onSettledChanged: requestPaint()
    onPaint: {
        const c = getContext("2d")
        c.clearRect(0, 0, width, height)
        c.beginPath()
        c.arc(19, 19, 15, 0, 2 * Math.PI)
        c.strokeStyle = S.ink
        c.lineWidth = 6
        c.stroke()
        c.lineWidth = 3
        c.strokeStyle = settled ? S.accent : S.amber
        if (settled) {
            c.stroke()
        } else {
            for (let i = 0; i < 4; i++) {
                const angle = i * Math.PI / 2
                c.beginPath()
                c.arc(19, 19, 15, angle + 0.27, angle + Math.PI/2 - 0.27)
                c.stroke()
            }
        }
    }
}
