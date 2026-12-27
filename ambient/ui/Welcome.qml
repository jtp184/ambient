import QtQuick
import QtQuick.Layouts
import "Style.js" as S

// The tour shares the real navigation and controls. It never starts a source.
Section {
    id: root
    required property var shell
    property int step: -1
    readonly property bool active: step >= 0
    readonly property var stops: [
        { page: "Settings", tab: 0, title: "Welcome to Ambient",
          text: "Check your camera and local models in Devices. You can add voice, whistles or hand poses later." },
        { page: "Workspace", title: "See where you’re looking",
          text: "Start the camera to see your aim on each display. Stay in Preview while you get comfortable." },
        { page: "Calibration", tab: 0, title: "Calibrate your gaze",
          text: "Check both eyes in the mirror. When you begin, follow the filled dot until the ring closes." },
        { page: "Calibration", tab: shell.actionsTab, title: "Practice a command",
          text: "Once calibrated, practice in Preview. Aim, press Enter when the ring closes, then confirm or press Esc." },
        { page: "Commands", tab: 1, title: "Choose your commands",
          text: "Select a phrase to change its action. You can also assign actions to whistles and hand poses." },
        { page: "Settings", tab: 2, title: "Set your limits",
          text: "Choose what needs confirmation. Switch to Control when you’re ready to act on your desktop." }
    ]
    readonly property var stop: stops[Math.max(0, step)]
    readonly property bool here: active && shell.page === stop.page &&
        (stop.tab === undefined || stop.tab === (shell.page === "Calibration" ? shell.calibrationIndex :
         shell.page === "Commands" ? shell.commandIndex : shell.settingsIndex))
    readonly property bool last: step === stops.length - 1
    visible: active && !shell.calibrating && !shell.testing && !shell.handTesting && !shell.requesting
    readonly property bool compact: shell.height < 560
    inset: compact ? 10 : 13; gap: 7; color: "#172923"; edge: "#396353"
    function visit(index) {
        step = index
        if (stop.page === "Calibration") shell.calibrate(stop.tab)
        else if (stop.page === "Commands") shell.commandsPage(stop.tab)
        else if (stop.page === "Settings") shell.settings(stop.tab)
        else shell.go(stop.page)
    }
    function finish(completed) {
        step = -1
        desk.finishTour()
        if (completed) shell.settings(0)
    }
    RowLayout {
        Layout.fillWidth: true; spacing: 8
        ColumnLayout {
            spacing: 4
            Copy { text: "TOUR  " + (root.step + 1) + " / " + root.stops.length; size: 11; strong: true; color: S.accent }
            Row {
                spacing: 2
                Repeater {
                    model: root.stops.length
                    Rectangle {
                        required property int index
                        width: 8; height: 3; radius: 1
                        color: index <= root.step ? S.accent : "#476159"
                    }
                }
            }
        }
        Copy {
            objectName: "tourTitle"
            Layout.leftMargin: 6; Layout.fillWidth: true
            text: root.compact && root.here ? root.stop.text : root.stop.title
            strong: !root.compact; size: root.compact ? 13 : 16; wrapMode: Text.Wrap
        }
        ActionButton {
            objectName: "skipTour"
            visible: !root.last || !root.here
            text: "Skip tour"; small: true; quiet: true; tint: S.sub
            onClicked: root.finish(false)
        }
        ActionButton {
            objectName: "backTour"
            visible: root.step > 0 && root.here
            text: "Back"; small: true
            onClicked: root.visit(root.step - 1)
        }
        ActionButton {
            objectName: "nextTour"
            text: !root.here ? "Resume" : root.last ? "Finish" : "Next"
            primary: true; small: true; glyph: root.here && root.last ? "check" : "right"
            onClicked: {
                if (!root.here) root.visit(root.step)
                else if (root.last) root.finish(true)
                else root.visit(root.step + 1)
            }
        }
    }
    Copy {
        visible: root.here && !root.compact
        Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub
        text: root.stop.text
    }
}
