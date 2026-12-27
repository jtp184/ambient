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

        DisplayMap {
            shell: root.shell
            Layout.fillWidth: true; Layout.fillHeight: true
            Layout.minimumHeight: root.height < 480 ? 131 : 165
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
