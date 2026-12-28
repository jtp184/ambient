import QtQuick
import QtQuick.Layouts
import "Style.js" as S

Rectangle {
    id: root
    required property string side
    required property var hand
    required property var colors
    required property bool running
    required property real aspect
    readonly property bool detected: points.length === 21
    readonly property bool certain: detected && !!hand && hand.side === side
    readonly property string status: !running ? "Example" : !detected ? "Waiting" :
        !certain ? "Side unclear" : hand.label
    objectName: side + "HandView"
    radius: 10; color: running ? "transparent" : S.base
    border.color: running ? "transparent" : S.divider
    // The live item covers only the painted image, excluding any letterbox.
    // Both wire axes are in original frame heights, already mirrored once.
    function project(p) { return [p[0] * width / aspect, p[1] * height] }
    readonly property var points: hand && hand.wire.length === 21 ? hand.wire.map(p => project(p)) : []
    readonly property var ys: points.map(p => p[1])
    readonly property real handTop: ys.length ? Math.min(...ys) : 0
    readonly property real handBottom: ys.length ? Math.max(...ys) : 0
    readonly property real span: {
        const xs = points.map(p => p[0])
        return xs.length ? Math.max(handBottom - handTop, Math.max(...xs) - Math.min(...xs)) : 0
    }
    RowLayout {
        id: heading
        visible: !root.running
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
        anchors.margins: 12; spacing: 7
        Rectangle {
            width: 7; height: 7; radius: 4
            color: S.dim
        }
        Copy {
            Layout.fillWidth: true
            text: S.label(root.side) + " hand"
            strong: true; size: 13
        }
        Copy {
            Layout.maximumWidth: root.width * 0.52
            text: root.status; size: 12
            color: S.dim
        }
    }
    Canvas {
        id: drawing
        objectName: root.side + "HandWire"
        anchors.top: root.running ? parent.top : heading.bottom; anchors.bottom: parent.bottom
        anchors.left: parent.left; anchors.right: parent.right
        anchors.margins: root.running ? 0 : 7
        visible: !root.running || root.detected
        // Examples are only for the idle page. Never fill in a missing hand.
        readonly property var example: [
            [47, 100], [62, 84], [72, 73], [83, 62], [93, 55],
            [61, 52], [65, 32], [68, 19], [70, 9],
            [48, 48], [48, 26], [48, 12], [48, 0],
            [36, 51], [32, 31], [29, 18], [27, 8],
            [25, 58], [18, 43], [13, 33], [8, 25]
        ]
        readonly property var joints: root.running ? root.points :
            root.side === "left" ? example : example.map(p => [100 - p[0], p[1]])
        onJointsChanged: requestPaint()
        onVisibleChanged: if (visible) requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        function fitExample() {
            const xs = joints.map(p => p[0]), ys = joints.map(p => p[1])
            const cx = (Math.max(...xs) + Math.min(...xs)) / 2
            const cy = (Math.max(...ys) + Math.min(...ys)) / 2
            const scale = Math.min((width-30)/Math.max(0.01, Math.max(...xs)-Math.min(...xs)),
                                   (height-30)/Math.max(0.01, Math.max(...ys)-Math.min(...ys)))
            return joints.map(p => [(p[0]-cx)*scale + width/2, (p[1]-cy)*scale + height/2])
        }
        onPaint: {
            const c = getContext("2d")
            c.reset()
            if (!available || height < 40 || width < 40 || joints.length !== 21) return
            const pts = root.running ? joints : fitExample()
            const scale = root.running ? Math.min(1, Math.max(0.5, root.span / 110)) : 1
            const chains = [[0,1,2,3,4], [0,5,6,7,8], [5,9,10,11,12], [9,13,14,15,16], [13,17,18,19,20], [17,0]]
            if (!root.running) {
                c.fillStyle = S.divider
                for (let x=width/2%21; x<width; x+=21)
                    for (let y=height/2%21; y<height; y+=21) c.fillRect(x,y,1.5,1.5)
            }
            c.lineJoin = "round"; c.lineCap = "round"
            const palm = root.running ? "#102b26" : S.raised
            c.beginPath()
            for (const j of [0,1,2,5,9,13,17]) c.lineTo(pts[j][0],pts[j][1])
            c.closePath()
            c.globalAlpha = root.running ? 0.26 : 1
            c.fillStyle = palm; c.fill()
            c.globalAlpha = 1
            for (const thick of [true,false]) {
                c.strokeStyle = thick ? palm : root.running ? S.accent : S.dim
                c.lineWidth = thick ? (root.running ? 4.5 * scale : Math.min(14, height/13)) : 2 * scale
                for (const chain of chains) {
                    c.beginPath()
                    for (const j of chain) c.lineTo(pts[j][0],pts[j][1])
                    c.stroke()
                }
            }
            for (let i=0; i<21; ++i) {
                if (i && i%4 === 0) continue
                c.beginPath()
                c.arc(pts[i][0],pts[i][1],scale * (i ? 2.7 : 4),0,2*Math.PI)
                if (root.running) {
                    c.strokeStyle = S.ink; c.lineWidth = 2.5 * scale; c.stroke()
                }
                c.fillStyle = root.detected ? S.text : S.sub; c.fill()
            }
            // Keep the joint at the measured tip. Spread nearby labels apart
            // continuously as fingers curl, without jumping between slots.
            const r = root.running ? Math.min(10, Math.max(3.5, root.span / 13)) : height < 155 ? 7 : 10
            c.textAlign = "center"; c.textBaseline = "middle"
            c.font = "bold " + Math.max(10, Math.round(r)+2) + "px sans-serif"
            const tips = [4,8,12,16,20].map(i => pts[i])
            const labels = tips.map(p => p.slice())
            for (let n=0; n<6; ++n) {
                for (let i=0; i<5; ++i) {
                    const a = labels[i]
                    for (let j=i+1; j<5; ++j) {
                        const b = labels[j]
                        const dx = b[0]-a[0], dy = b[1]-a[1]
                        const d = Math.hypot(dx,dy)
                        if (d >= 2*r+1) continue
                        const gap = (2*r+1-d)/2
                        const x = d ? gap*dx/d : 0, y = d ? gap*dy/d : gap
                        a[0] -= x; a[1] -= y; b[0] += x; b[1] += y
                    }
                    a[0] = Math.max(r,Math.min(width-r,a[0]))
                    a[1] = Math.max(r,Math.min(height-r,a[1]))
                }
            }
            for (let i=0; i<5; ++i) {
                const tip = tips[i]
                c.beginPath()
                c.moveTo(tip[0],tip[1]); c.lineTo(labels[i][0],labels[i][1])
                c.strokeStyle = root.colors[i]; c.lineWidth = 1.5; c.stroke()
                c.beginPath()
                c.arc(tip[0],tip[1],2.4*scale,0,2*Math.PI)
                c.fillStyle = root.colors[i]; c.fill()
            }
            for (let i=0; i<5; ++i) {
                const tip = labels[i]
                c.beginPath()
                c.arc(tip[0],tip[1],r,0,2*Math.PI)
                c.fillStyle = root.colors[i]; c.fill()
                c.strokeStyle = S.base; c.lineWidth = 1.5; c.stroke()
                c.fillStyle = S.base
                if (r >= 6.5) c.fillText(String(i+1),tip[0],tip[1])
            }
        }
    }
    Rectangle {
        visible: root.running && root.detected && root.width > width
        readonly property var wrist: root.points[0] || [0, 0]
        x: Math.max(4, Math.min(root.width - width - 4, wrist[0] - width/2))
        y: root.handBottom + height + 18 <= root.height ? root.handBottom + 14 :
            Math.max(4, Math.min(root.height - height - 4, root.handTop - height - 14))
        width: label.implicitWidth + 16; height: 22; radius: 7
        color: "#dc101316"
        Copy {
            id: label
            anchors.centerIn: parent; strong: true; size: 12
            text: root.certain ? S.label(root.side) : "Side unclear"
            color: root.certain ? S.accent : S.amber
        }
    }
}
