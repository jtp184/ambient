import QtQuick
import "Style.js" as S

// A heavier mint stroke signals a settled target.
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
        c.lineWidth = settled ? 4 : 2
        c.strokeStyle = settled ? S.accent : S.amber
        c.stroke()
    }
}
