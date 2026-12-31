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
    property bool cameraView: false
    readonly property bool showingCamera: visible && cameraView && shell.visible &&
        shell.visibility !== Window.Minimized && !shell.calibrating
    onShowingCameraChanged: desk.workspace.show(showingCamera)
    onCameraViewChanged: contentY = 0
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

        Item {
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.minimumHeight: root.cameraView ? 238 : root.height < 480 ? 131 : 165
            DisplayMap {
                anchors.fill: parent
                visible: !root.cameraView
                shell: root.shell
                leading: toggle.width + 12
            }
            Loader {
                anchors.fill: parent
                active: root.showingCamera
                sourceComponent: WorkspaceCamera { shell: root.shell; leading: toggle.width + 12 }
            }
            Row {
                id: toggle
                anchors.top: parent.top; anchors.left: parent.left; anchors.margins: 12
                spacing: 2
                ActionButton {
                    objectName: "workspaceMonitors"
                    text: "Monitors"; glyph: "display"; small: true; quiet: true
                    selected: !root.cameraView
                    tint: selected ? S.accent : S.sub
                    onClicked: root.cameraView = false
                }
                ActionButton {
                    objectName: "workspaceCamera"
                    text: "Camera"; glyph: "camera"; small: true; quiet: true
                    selected: root.cameraView
                    tint: selected ? S.accent : S.sub
                    help: "See tracked eyes, hands and microphone activity"
                    onClicked: root.cameraView = true
                }
            }
        }

        RowLayout {
            visible: !root.shell.requesting && !root.prefs.control &&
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
                objectName: "next"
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
