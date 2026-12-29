import QtQuick
import QtQuick.Layouts
import "Style.js" as S
import "Setup.js" as Guide

Section {
    id: root
    required property var shell
    property int step: -1
    property bool saved: false
    readonly property bool active: step >= 0
    readonly property var stops: [
        { page: "Settings", tab: 0 },
        { page: "Workspace" },
        { page: "Calibration", tab: 0 },
        { page: "Calibration", tab: shell.actionsTab },
        { page: "Commands", tab: 1 },
        { page: "Settings", tab: 2 }
    ]
    readonly property var stop: stops[Math.max(0, step)]
    readonly property var guide: Guide.tour(Math.max(0, step), shell, saved, practiced)
    readonly property bool here: {
        if (!active) return false
        if (saved) return shell.page === "Workspace"
        if (step === 4) return shell.page === "Commands" ||
            (shell.page === "Calibration" && shell.calibrationIndex === 3)
        return shell.page === stop.page && (stop.tab === undefined ||
            stop.tab === (shell.page === "Calibration" ? shell.calibrationIndex : shell.settingsIndex))
    }
    // The confirmation toast is brief. Keep the successful step visible
    // until practice ends, even if the user takes time to read the cue.
    property bool practiced: false
    readonly property bool rehearsing: here && step === 3 && shell.prefs.rehearsing
    onRehearsingChanged: practiced = false
    Connections {
        target: desk
        function onMessageChanged() {
            if (root.rehearsing && desk.message.kind === "preview") root.practiced = true
        }
    }
    readonly property bool last: step === stops.length - 1
    visible: active && (!shell.viewingScene || shell.page === "Workspace") && !shell.calibrating && !shell.testing && !shell.handTesting && !shell.requesting
    readonly property bool compact: shell.height < 650
    inset: compact ? 10 : 14; gap: compact ? 4 : 8
    color: here ? "#172923" : S.surface; edge: here ? "#396353" : S.line

    function visit(index) {
        saved = false
        step = index
        if (stop.page === "Calibration") shell.calibrate(stop.tab)
        else if (stop.page === "Commands") shell.commandsPage(stop.tab)
        else if (stop.page === "Settings") shell.settings(stop.tab)
        else shell.go(stop.page)
    }
    // Follow Ambient's own route into alignment, results and the saved map.
    // Exploring unrelated panes leaves the user a way back to the same step.
    function follow(section) {
        if (!here || shell.handTesting) return
        if (section === "Calibration" && step <= 3) {
            saved = false
            step = 2
        } else if (section === "Workspace" && step === 2) {
            saved = true
        }
    }
    function finish(completed) {
        step = -1
        saved = false
        desk.finishTour()
        if (!completed) return
        if (shell.prefs.canRequest) shell.go("Workspace")
        else if (shell.camera) shell.calibrate(0)
        else shell.settings(0)
    }
    RowLayout {
        Layout.fillWidth: true; spacing: 7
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
            text: root.here ? root.guide.title : "Tour paused  ·  " + root.stop.page
            strong: true; size: root.compact ? 15 : 17; wrapMode: Text.Wrap
        }
        ActionButton {
            objectName: "skipTour"
            visible: !root.last || !root.here || root.shell.prefs.control
            text: "Skip tour"; small: true; quiet: true; tint: S.sub
            onClicked: root.finish(false)
        }
        ActionButton {
            objectName: "backTour"
            visible: root.step > 0 && root.here && !root.shell.prefs.control
            text: "Back"; small: true
            onClicked: root.visit(root.step - 1)
        }
        ActionButton {
            objectName: "nextTour"
            visible: !root.shell.prefs.control
            text: !root.here ? "Resume" : root.guide.next
            primary: !root.here || (!root.guide.target && !root.shell.demoPending) || root.last
            small: true; glyph: root.here && root.last ? "check" : "right"
            onClicked: {
                if (!root.here && root.saved) root.shell.go("Workspace")
                else if (!root.here && root.step === 4) root.shell.go("Commands")
                else if (!root.here) root.visit(root.step)
                else if (root.last) root.finish(true)
                else root.visit(root.step + 1)
            }
        }
    }
    RowLayout {
        visible: root.here
        Layout.fillWidth: true; spacing: 10
        Copy {
            objectName: "tourDetail"
            Layout.fillWidth: true; wrapMode: Text.Wrap; elide: Text.ElideNone
            color: "#d0e0db"; size: root.compact ? 13 : 14
            text: root.guide.detail
        }
        ActionButton {
            objectName: "showTourStep"
            visible: !!root.guide.jump
            small: true; glyph: "down"; text: root.guide.jump
            onClicked: root.shell.showGazeStep()
        }
    }
}
