import QtQuick
import QtQuick.Layouts
import "Style.js" as S

PageScroll {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var sample: desk.hands.preview
    readonly property bool running: shell.handTesting
    readonly property bool ready: prefs.models.hands === "ready"
    readonly property bool needsCamera: !shell.camera && !["camera", "tracking"].includes(shell.cameraStep.action)
    readonly property bool tracking: running && prefs.hands
    onVisibleChanged: {
        if (!visible && running) desk.hands.practice(false)
        contentY = 0
    }
    Section {
        OptionRow {
            title: "Try a hand pose"
            detail: !root.ready ? "Get the hand model to preview gestures." :
                root.needsCamera ? root.shell.cameraStep.title + ". " + root.shell.cameraStep.detail : root.running ?
                "Show one hand. Lower it between gestures." :
                "Preview enables Attentive mode and stops the microphone and desktop control. Gestures won’t run commands."
            ActionButton {
                objectName: "previewHands"
                text: root.running ? "End test" : !root.ready ? "Get hand model" :
                    root.needsCamera ? root.shell.cameraStep.button : "Preview hands"
                enabled: !root.prefs.review
                small: true; primary: !root.running
                onClicked: if (root.running) desk.hands.practice(false); else root.shell.handSetup()
            }
        }
        Rectangle {
            visible: root.running
            Layout.fillWidth: true; Layout.preferredHeight: root.shell.height < 650 ? 154 : 225
            color: S.base; radius: 10
            Canvas {
                id: wire
                objectName: "handWire"
                anchors.fill: parent; anchors.margins: 14
                readonly property var joints: root.sample.wire
                visible: root.tracking && joints.length === 21
                onJointsChanged: requestPaint()
                onPaint: {
                    const c = getContext("2d")
                    c.reset()
                    if (!visible) return
                    const xs = joints.map(p => p[0]), ys = joints.map(p => p[1])
                    const scale = Math.min((width-12)/Math.max(0.01, Math.max(...xs)-Math.min(...xs)),
                                           (height-12)/Math.max(0.01, Math.max(...ys)-Math.min(...ys)))
                    c.translate(width/2-scale*(Math.max(...xs)+Math.min(...xs))/2,
                                height/2-scale*(Math.max(...ys)+Math.min(...ys))/2)
                    c.strokeStyle = S.accent; c.lineWidth = 2.5
                    for (const chain of [[0,1,2,3,4], [0,5,6,7,8], [5,9,10,11,12], [9,13,14,15,16], [13,17,18,19,20], [17,0]]) {
                        c.beginPath()
                        for (const j of chain) c.lineTo(xs[j]*scale, ys[j]*scale)
                        c.stroke()
                    }
                    for (let i=0; i<21; ++i) {
                        c.beginPath()
                        c.arc(xs[i]*scale, ys[i]*scale, i && i%4 === 0 ? 5 : 3.5, 0, 2*Math.PI)
                        c.fillStyle = i && i%4 === 0 ? S.amber : S.text
                        c.fill()
                    }
                }
            }
            Column {
                visible: !wire.visible; spacing: 10; anchors.centerIn: parent
                Glyph { width: 42; anchors.horizontalCenter: parent.horizontalCenter; name: "hand"; color: S.accent }
                Copy {
                    color: S.sub
                    text: !root.tracking ? "Waiting for hand tracking" : "Show one hand"
                }
            }
            Rectangle { visible: root.sample.recording; anchors.bottom: parent.bottom; height: 4; width: parent.width * root.sample.progress; color: S.accent }
        }
        OptionRow {
            visible: root.running
            title: root.sample.captured ? "Pose captured" : root.sample.recording ? "Hold still for seven frames" :
                wire.visible ? (root.sample.label === "Unknown" ? "Unrecognized pose" : root.sample.label) : "Custom gestures"
            detail: root.sample.captured ? "Name this pose and choose its action below." :
                root.sample.recording ? "Keep your fingers visible. Open palm is reserved for Cancel." :
                root.sample.action ? "Assigned to " + root.sample.action :
                wire.visible && root.sample.label !== "Unknown" ? "No action assigned. Choose one in Commands → Hands." :
                "Use a distinct finger shape. Try a bent index or three raised fingers."
            ActionButton {
                objectName: "capturePose"
                text: root.sample.captured ? "Retake" : "Capture pose"
                small: true; enabled: root.tracking && !root.sample.recording
                onClicked: desk.hands.record()
            }
        }
        RowLayout {
            visible: root.sample.captured
            Layout.fillWidth: true; spacing: 8
            Field {
                id: name; objectName: "poseName"; Accessible.name: "Gesture name"
                placeholderText: "Pose name"; maximumLength: 40; Layout.fillWidth: true
            }
            Picker {
                id: command; objectName: "poseAction"; Accessible.name: "Gesture action"
                model: root.prefs.hand.actions.map(c => c.name)
            }
            ActionButton {
                objectName: "savePose"; text: "Save"; primary: true; small: true; enabled: !!name.text.trim()
                onClicked: if (desk.hands.save(name.text, root.prefs.hand.actions[command.currentIndex].id)) name.clear()
            }
        }
        ActionButton { text: "Gesture commands"; small: true; onClicked: root.shell.commandsPage(3) }
    }
}
