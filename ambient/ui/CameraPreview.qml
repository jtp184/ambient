import QtQuick
import QtQuick.Layouts
import "Style.js" as S

Rectangle {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property bool on: shell.camera
    radius: 11
    color: "#101518"; border.color: S.line
    Image {
        anchors.fill: parent; anchors.margins: 4
        Accessible.name: "Camera mirror"
        fillMode: Image.PreserveAspectFit
        cache: false
        visible: root.visible && root.prefs.mirror && root.shell.live.frame > 0
        source: visible ? "image://session/camera/" + root.shell.live.frame : ""
    }
    ColumnLayout {
        visible: !root.prefs.mirror || !root.shell.live.frame
        anchors.centerIn: parent
        spacing: 13
        Glyph { Layout.alignment: Qt.AlignHCenter; name: "camera"; width: 32; color: S.dim }
        Copy {
            Layout.alignment: Qt.AlignHCenter
            text: root.on ? root.prefs.mirror ? "Aligning camera…" : "Mirror hidden" :
                root.shell.busy ? "Starting camera…" : "Camera off"
            color: S.dim; size: 14
        }
    }
}
