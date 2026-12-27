import QtQuick
import QtQuick.Layouts
import "Style.js" as S

PageScroll {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var step: shell.cameraStep
    readonly property bool ready: prefs.canRequest
    property bool tour: prefs.welcome
    onVisibleChanged: if (visible) contentY = 0

    Welcome {
        id: welcome
        visible: root.tour
        onDone: {
            root.tour = false
            desk.finishTour()
            root.contentY = 0
        }
    }
    Section {
        edge: root.ready ? S.divider : "#49655b"
        OptionRow {
            title: root.step.title
            detail: root.step.detail
            glyph: root.ready ? "check" : "camera"
            ActionButton {
                objectName: "setupCamera"
                text: root.step.button
                primary: !root.ready && !root.shell.busy && root.step.action !== "cancel-download"
                enabled: root.shell.canTakeStep
                small: true
                onClicked: root.shell.followCameraStep()
            }
        }
        OptionRow {
            visible: root.ready
            title: "Confirm a command"
            detail: "Practice in Preview without changing your desktop."
            glyph: "target"
            ActionButton {
                objectName: "setupRehearse"
                text: root.prefs.control ? "Practice in Preview" : "Start practice"
                small: true; enabled: !root.shell.requesting
                onClicked: {
                    root.shell.calibrate(root.shell.actionsTab)
                    desk.action("rehearse")
                }
            }
        }
    }

    Section {
        heading: "Optional inputs"
        gap: 12
        Repeater {
            model: [
                ["voice", "Voice", "Test a phrase", "289 MB", 1],
                ["mic", "Whistles", "Calibrate whistles", "", 2],
                ["hands", "Hands", "Preview both hands", "8.4 MB", 3]
            ]
            OptionRow {
                id: input
                required property var modelData
                readonly property string group: modelData[0]
                readonly property bool ready: group === "mic" || root.prefs.models[group] === "ready"
                readonly property bool fetching: root.prefs.download === group
                readonly property bool review: S.needsReview(root.prefs.models[group])
                title: group === "voice" && !ready ? "Voice (English)" : modelData[1]
                glyph: group === "hands" ? "hand" : group
                detail: fetching ? root.prefs.progress : review ? "Check the model in Devices." : ""
                ActionButton {
                    objectName: "setup" + input.modelData[1]
                    text: input.ready ? input.modelData[2] : input.fetching ? "Cancel" :
                          input.review ? "Review files" : "Get " + input.modelData[3]
                    help: input.ready ? "Open Calibration → " + input.modelData[1] : ""
                    Accessible.name: text + " · " + input.title
                    small: true
                    enabled: input.ready || !root.prefs.download || input.fetching
                    onClicked: {
                        if (input.ready) root.shell.calibrate(input.modelData[4])
                        else if (input.review) root.shell.settings(0, "models")
                        else desk.action(input.fetching ? "cancel-download" : "get-" + input.group)
                    }
                }
            }
        }
    }
    Section {
        visible: !root.prefs.linux || !root.prefs.i3Running || root.prefs.conflicts.length > 0
        OptionRow {
            visible: !root.prefs.linux || !root.prefs.i3Running
            title: root.prefs.linux ? "i3 unavailable" : "Desktop control requires X11"
            detail: "Use i3 with i3-msg on X11 for window and workspace commands."
            glyph: "display"
            ActionButton {
                objectName: "setupRefresh"
                text: "Refresh"; glyph: "refresh"; small: true
                onClicked: desk.action("refresh")
            }
        }
        OptionRow {
            visible: root.prefs.conflicts.length > 0
            title: "Some shortcuts are taken"
            glyph: "Commands"
            ActionButton { text: "Review keys"; small: true; onClicked: root.shell.commandsPage(0) }
        }
    }
    RowLayout {
        Layout.fillWidth: true
        Copy { Layout.fillWidth: true; color: S.dim; size: 13; text: "Ambient " + root.prefs.version }
        ActionButton {
            visible: !root.tour
            objectName: "restartTour"
            text: "Replay tour"; glyph: "refresh"; small: true; quiet: true
            onClicked: { welcome.step = 0; root.tour = true; root.contentY = 0 }
        }
        ActionButton {
            objectName: "setupDevices"; text: "Devices and models"; glyph: "Settings"; small: true; quiet: true
            onClicked: root.shell.settings(0)
        }
    }
}
