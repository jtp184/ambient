import QtQuick
import "Style.js" as S

// One stroke for one breath. Each separate note gets its own horizontal mark.
Canvas {
    id: cue
    required property string pattern
    property color tint: S.accent
    onPatternChanged: requestPaint()
    onTintChanged: requestPaint()
    onWidthChanged: requestPaint()
    onHeightChanged: requestPaint()
    onVisibleChanged: if (visible) requestPaint()
    onPaint: {
        const c = getContext("2d")
        c.reset()
        c.strokeStyle = tint
        c.lineWidth = 3; c.lineCap = "round"
        const hi = 5, lo = height - 5, w = width - 3
        c.beginPath()
        if (pattern === "arch" || pattern === "dip") {
            const start = pattern === "arch" ? lo : hi
            const turn = pattern === "arch" ? hi : lo
            c.moveTo(3,start)
            c.bezierCurveTo(w * 0.18, start, w * 0.25, turn, width/2, turn)
            c.bezierCurveTo(w * 0.75, turn, w * 0.9, start, w, start)
        } else if (pattern.includes("-")) {
            const up = pattern === "up-down"
            for (let i=0; i<3; ++i) {
                const y = (i===1) === up ? hi : lo
                c.moveTo(3+i*width/3,y); c.lineTo((i+1)*width/3-3,y)
            }
        } else {
            c.moveTo(3, pattern === "high" || pattern === "fall" ? hi : lo)
            c.lineTo(w, pattern === "high" || pattern === "rise" ? hi : lo)
        }
        c.stroke()
    }
}
