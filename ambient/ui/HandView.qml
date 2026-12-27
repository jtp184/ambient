import QtQuick
import QtQuick.Layouts
import "Style.js" as S

Rectangle {
    id: root
    required property string side
    required property var hand
    required property var colors
    required property bool running
    readonly property bool detected: !!hand && hand.wire.length === 21
    readonly property bool certain: detected && hand.side === side
    readonly property string status: !running ? "Example" : !detected ? "Waiting" :
        !certain ? "Side unclear" : hand.label
    objectName: side + "HandView"
    Layout.fillWidth: true; Layout.fillHeight: true
    radius: 10; color: S.base; border.color: detected ? certain ? S.wash : S.amber : S.divider
    RowLayout {
        id: heading
        anchors.left: parent.left; anchors.right: parent.right; anchors.top: parent.top
        anchors.margins: 12; spacing: 7
        Rectangle {
            width: 7; height: 7; radius: 4
            color: root.detected ? root.certain ? S.accent : S.amber : S.dim
        }
        Copy {
            Layout.fillWidth: true
            text: root.detected && !root.certain ? "Hand" : S.label(root.side) + " hand"
            strong: true; size: 13
        }
        Copy {
            Layout.maximumWidth: root.width * 0.52
            text: root.status; size: 12
            color: root.detected ? root.certain ? S.accent : S.amber : S.dim
        }
    }
    Canvas {
        id: drawing
        objectName: root.side + "HandWire"
        anchors.top: heading.bottom; anchors.bottom: parent.bottom
        anchors.left: parent.left; anchors.right: parent.right
        anchors.margins: 7
        // A mirrored example stays in place when the camera has no landmarks.
        readonly property var example: [
            [47, 100], [62, 84], [72, 73], [83, 62], [93, 55],
            [61, 52], [65, 32], [68, 19], [70, 9],
            [48, 48], [48, 26], [48, 12], [48, 0],
            [36, 51], [32, 31], [29, 18], [27, 8],
            [25, 58], [18, 43], [13, 33], [8, 25]
        ]
        readonly property var joints: root.detected ? root.hand.wire :
            root.side === "left" ? example : example.map(p => [100 - p[0], p[1]])
        onJointsChanged: requestPaint()
        onWidthChanged: requestPaint()
        onHeightChanged: requestPaint()
        opacity: root.running && !root.detected ? 0.38 : 1
        onPaint: {
            const c = getContext("2d")
            c.reset()
            if (!available || height < 40 || width < 40) return
            const xs = joints.map(p => p[0]), ys = joints.map(p => p[1])
            const cx = (Math.max(...xs) + Math.min(...xs)) / 2
            const cy = (Math.max(...ys) + Math.min(...ys)) / 2
            const scale = Math.min((width-30)/Math.max(0.01, Math.max(...xs)-Math.min(...xs)),
                                   (height-30)/Math.max(0.01, Math.max(...ys)-Math.min(...ys)))
            const pts = joints.map(p => [(p[0]-cx)*scale + width/2, (p[1]-cy)*scale + height/2])
            const chains = [[0,1,2,3,4], [0,5,6,7,8], [5,9,10,11,12], [9,13,14,15,16], [13,17,18,19,20], [17,0]]
            c.fillStyle = S.divider
            for (let x=width/2%21; x<width; x+=21)
                for (let y=height/2%21; y<height; y+=21) c.fillRect(x,y,1.5,1.5)
            c.lineJoin = "round"; c.lineCap = "round"
            const palm = root.detected ? S.wash : S.raised
            c.beginPath()
            for (const j of [0,1,2,5,9,13,17]) c.lineTo(pts[j][0],pts[j][1])
            c.closePath()
            c.fillStyle = palm; c.fill()
            for (const thick of [true,false]) {
                c.strokeStyle = thick ? palm : root.detected ? S.accent : S.dim
                c.lineWidth = thick ? Math.min(14, height/13) : 2
                for (const chain of chains) {
                    c.beginPath()
                    for (const j of chain) c.lineTo(pts[j][0],pts[j][1])
                    c.stroke()
                }
            }
            for (let i=0; i<21; ++i) {
                if (i && i%4 === 0) continue
                c.beginPath()
                c.arc(pts[i][0],pts[i][1],i ? 2.7 : 4,0,2*Math.PI)
                c.fillStyle = root.detected ? S.text : S.sub; c.fill()
            }
            // Use the same numbers as the legend so colors are optional.
            const r = height < 155 ? 7 : 10
            c.textAlign = "center"; c.textBaseline = "middle"
            c.font = "bold " + Math.max(10, r+2) + "px sans-serif"
            const labels = []
            for (let i=0; i<5; ++i) {
                const tip = pts[(i+1)*4]
                // Curled fingers can overlap. Move their badges just far
                // enough to read them and connect each to its actual tip.
                let x = tip[0], y = tip[1]
                for (let j=0; j<144; ++j) {
                    if (x>=r && x<=width-r && y>=r && y<=height-r &&
                        labels.every(p => Math.hypot(x-p[0], y-p[1]) >= 2*r)) break
                    const angle = j * Math.PI/6, offset = 4 * (1+Math.floor(j/12))
                    x = tip[0] + Math.cos(angle)*offset
                    y = tip[1] + Math.sin(angle)*offset
                }
                labels.push([x,y])
                c.beginPath()
                c.moveTo(tip[0],tip[1]); c.lineTo(x,y)
                c.strokeStyle = root.colors[i]; c.lineWidth = 1.5; c.stroke()
            }
            for (let i=0; i<5; ++i) {
                const tip = labels[i]
                c.beginPath()
                c.arc(tip[0],tip[1],r,0,2*Math.PI)
                c.fillStyle = root.colors[i]; c.fill()
                c.strokeStyle = S.base; c.lineWidth = 1.5; c.stroke()
                c.fillStyle = S.base
                c.fillText(String(i+1),tip[0],tip[1])
            }
        }
    }
}
