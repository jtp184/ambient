import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "Style.js" as S

Flickable {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var step: shell.cameraStep
    readonly property bool ready: prefs.canRequest
    readonly property bool sceneOpen: desk.scene.state.source === "camera"
    onSceneOpenChanged: contentY = 0
    interactive: !sceneOpen
    readonly property bool demoPlaying: demo.visible && demo.playing
    readonly property string demoPhase: demo.phase
    function demoEnter() { demo.advance() }
    function demoCancel() { demo.reset(true) }
    onVisibleChanged: contentY = 0
    contentWidth: width
    contentHeight: Math.max(height, column.implicitHeight)
    boundsBehavior: Flickable.StopAtBounds
    clip: true
    ScrollBar.vertical: ScrollBar {}

    ColumnLayout {
        id: column
        width: root.width
        height: root.contentHeight
        spacing: root.height < 480 ? 12 : 20

        TourDemo {
            id: demo
            visible: root.shell.showDemo
            Layout.fillWidth: true; Layout.fillHeight: true
        }
        Item {
            visible: !demo.visible
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.minimumHeight: root.sceneOpen ? 200 : root.height < 480 ? 131 : 165

            DisplayMap {
                anchors.fill: parent
                visible: !root.sceneOpen
                shell: root.shell
                leading: toggle.visible ? toggle.width + 12 : 0
            }
            Loader {
                anchors.fill: parent
                active: root.sceneOpen
                sourceComponent: SceneView { shell: root.shell; leading: toggle.width }
            }
            // One persistent control, including during setup and inference.
            ActionButton {
                id: toggle
                objectName: "workspaceScene"
                anchors.top: parent.top; anchors.left: parent.left; anchors.margins: 12
                visible: root.shell.canInspect || root.sceneOpen
                text: "3D scene"; glyph: "scene"; small: true
                checkable: true; checked: root.sceneOpen; selected: checked
                help: checked ? "Hide the camera scene   ·   Esc" :
                    "Show the full camera view in 3D, including outside the gaze crop"
                onClicked: if (root.sceneOpen) desk.scene.close(); else desk.scene.open("camera")
            }
        }

        RowLayout {
            visible: !root.sceneOpen && !demo.visible && !root.shell.requesting && !root.prefs.control &&
                (!root.shell.guided || !root.ready || !!root.shell.msg.text) &&
                (root.step.action !== "camera" || !!root.shell.msg.text)
            Layout.fillWidth: true
            spacing: 20
            ColumnLayout {
                Layout.fillWidth: true; spacing: 5
                Copy {
                    objectName: "nextTitle"
                    visible: !root.ready && root.step.action !== "camera"
                    Layout.fillWidth: true; strong: true; size: 18; wrapMode: Text.Wrap
                    text: root.step.title
                }
                Copy {
                    objectName: "nextDetail"
                    Layout.fillWidth: true; wrapMode: Text.Wrap; elide: Text.ElideNone
                    text: root.shell.msg.text ? root.shell.feedback : !root.ready ? root.step.detail :
                          root.prefs.linux ? "Desktop actions are off. Choose Control to enable them." :
                          "Desktop actions require an X11 session."
                    color: root.shell.msg.kind === "error" ? S.red : root.shell.msg.kind === "cancel" ? S.amber :
                           root.shell.msg.text ? S.accent : S.sub
                }
            }
            ActionButton {
                objectName: "next"; guided: root.shell.tourTarget === objectName
                visible: root.step.action !== "camera"
                text: root.step.button; glyph: root.step.glyph
                small: root.height < 480
                primary: !root.ready && root.step.action !== "cancel-download" && !root.shell.busy
                enabled: root.shell.canTakeStep
                onClicked: root.shell.followCameraStep()
            }
        }
        CommandPanel {
            shell: root.shell
            visible: root.prefs.control || root.shell.requesting
        }
    }
}
