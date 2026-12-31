import QtQuick
import QtQuick.Layouts
import "Style.js" as S

ColumnLayout {
    id: root
    required property var shell
    property bool setup: false
    readonly property var prefs: shell.prefs
    readonly property var opts: prefs.options
    readonly property var camIds: ["auto"].concat(prefs.cameras.map(d => d.id))
    readonly property var micNames: ["default"].concat(prefs.microphones.filter(n => n !== "default"))
    Layout.fillWidth: true
    spacing: setup ? 12 : 18
    OptionRow {
        title: "Camera"
        detail: root.prefs.cameraName || (!root.prefs.cameras.length ? "Connect a camera and refresh." :
            root.setup && root.opts.camera === "auto" ? root.prefs.cameras[0].label : "")
        glyph: "camera"
        Picker {
            objectName: "cameraInput"
            Accessible.name: "Camera"
            Layout.preferredWidth: Math.min(285, root.shell.width / root.shell.panelScale * 0.31)
            model: ["Automatic"].concat(root.prefs.cameras.map(d => d.label))
            currentIndex: {
                const i = root.camIds.indexOf(root.opts.camera)
                if (i >= 0) return i
                const path = root.prefs.cameras.findIndex(c => c.path === root.opts.camera)
                return path < 0 ? -1 : path + 1
            }
            displayText: currentIndex < 0 ? "Disconnected camera" : currentText
            onActivated: i => desk.edit("desktop.camera", root.camIds[i])
        }
        ActionButton { objectName: "refreshCamera"; glyph: "refresh"; help: "Refresh cameras"; quiet: true; small: true; onClicked: desk.action("refresh") }
    }
    OptionRow {
        title: "Capture size"
        detail: root.shell.camera ? "Receiving " + root.prefs.resolution + " at " + root.shell.live.fps + " fps" : ""
        Picker {
            objectName: "resolution"
            Accessible.name: "Capture size"
            model: root.prefs.resolutions.map(s => s.replace("x"," × "))
            currentIndex: root.prefs.resolutions.indexOf(root.opts.resolution)
            onActivated: i => desk.edit("desktop.resolution", root.prefs.resolutions[i])
        }
    }
    ScaleRow {
        visible: !root.setup
        title: "Tracking rate"
        key: "desktop.frame_rate"; low: 10; high: 30; step: 1
        current: root.opts.frame_rate; suffix: " fps"
    }
    Rectangle { Layout.fillWidth: true; height: 1; color: S.divider }
    OptionRow {
        title: "Microphone"
        detail: root.shell.micOn ? root.prefs.micName : root.prefs.searching ? "Looking for microphones…" :
                root.prefs.microphones.length ? "" : "Refresh to list inputs."
        glyph: "mic"
        Picker {
            objectName: "microphoneInput"
            Accessible.name: "Microphone"
            Layout.preferredWidth: Math.min(285, root.shell.width / root.shell.panelScale * 0.31)
            model: ["System default"].concat(root.micNames.slice(1))
            currentIndex: root.micNames.indexOf(root.opts.microphone)
            displayText: currentIndex < 0 ? root.opts.microphone : currentText
            onActivated: i => desk.edit("desktop.microphone", root.micNames[i])
        }
        ActionButton {
            objectName: "refreshMic"
            glyph: "refresh"; help: "Refresh microphones"; enabled: !root.prefs.searching
            quiet: true; small: true; onClicked: desk.action("inputs")
        }
    }
}
