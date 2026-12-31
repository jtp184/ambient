import QtQuick
import QtQuick.Layouts
import "Style.js" as S

Item {
    id: root
    objectName: "setupWizard"
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var steps: ["Devices", "Models", "Nicknames", "Speech", "Calibration"]
    readonly property var titles: ["Confirm your devices", "Choose local models",
        "Name your workspaces", "Choose a speaking voice", "What would you like to set up first?"]
    readonly property var details: [
        "The camera and microphone stay off until you start them. Refresh to list microphones.",
        "Download only what you want. Whistle and keyboard tests work without models.",
        "Give a workspace or display a name you can say. You can add more in Commands later.",
        "Listen to a sample for calibration and choose whether to hear spoken replies.",
        "Calibration opens in Preview. You can switch inputs there at any time."
    ]
    property int step: 0
    readonly property bool last: step === steps.length - 1
    readonly property bool compact: height < 620
    readonly property bool problem: shell.msg.kind === "error" && !!shell.msg.text

    function next() {
        if (step === 2 && !names.savePending()) return
        if (!last) {
            ++step
            return
        }
        shell.calibrate(start.currentIndex)
        desk.finishSetup()
    }
    onStepChanged: {
        if (shell.audio.busy) desk.playback.stop()
        if (shell.msg.text) desk.action("dismiss")
        if (step === 2) desk.refreshDestinations()
        nextButton.forceActiveFocus(Qt.OtherFocusReason)
    }
    ColumnLayout {
        anchors.horizontalCenter: parent.horizontalCenter
        anchors.top: parent.top; anchors.bottom: parent.bottom
        anchors.topMargin: root.compact ? 14 : 28
        anchors.bottomMargin: root.compact ? 16 : 26
        width: Math.min(820, root.width - (root.compact ? 52 : 70))
        spacing: root.compact ? 12 : 19

        RowLayout {
            Layout.fillWidth: true; spacing: 10
            Image { source: "ambient.svg"; sourceSize: Qt.size(72, 72); Layout.preferredWidth: 32; Layout.preferredHeight: 32 }
            Copy { size: 18; strong: true; text: "Ambient setup" }
            Copy {
                Layout.fillWidth: true
                color: S.dim; size: 13
                text: "  /  " + S.label(root.prefs.profile)
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.SizeAllCursor
                    onPressed: root.shell.startSystemMove()
                }
            }
            ActionButton {
                objectName: "skipSetup"
                quiet: true; small: true; text: "Skip setup"; tint: S.sub
                help: "Keep your choices and open Workspace"
                onClicked: { root.shell.go("Workspace"); desk.finishSetup() }
            }
            ActionButton {
                glyph: "close"; quiet: true; small: true; tint: S.sub; help: "Quit and finish setup later"
                onClicked: root.shell.close()
            }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 8
            Repeater {
                model: root.steps
                ColumnLayout {
                    required property int index
                    required property string modelData
                    Layout.fillWidth: true; Layout.preferredWidth: 1
                    spacing: 6
                    Rectangle {
                        Layout.fillWidth: true; height: 3; radius: 1.5
                        color: index <= root.step ? S.accent : S.line
                    }
                    Copy {
                        Layout.fillWidth: true; size: 13; strong: index === root.step
                        color: index === root.step ? S.accent : index < root.step ? S.sub : S.dim
                        text: (index + 1) + "  " + modelData
                    }
                }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true; spacing: 5
            Copy {
                objectName: "setupTitle"
                Layout.fillWidth: true; wrapMode: Text.Wrap
                text: root.titles[root.step]; size: root.compact ? 22 : 26; strong: true
            }
            Copy { Layout.fillWidth: true; wrapMode: Text.Wrap; text: root.details[root.step]; color: S.sub }
        }
        StackLayout {
            Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0
            currentIndex: root.step
            PageScroll {
                Section {
                    inset: root.compact ? 12 : 21
                    DeviceInputs { shell: root.shell; setup: true }
                }
                DisplaySettings { prefs: root.prefs }
            }
            PageScroll {
                Section {
                    inset: root.compact ? 12 : 21
                    ModelChoices { prefs: root.prefs; spacing: root.compact ? 12 : 18 }
                }
            }
            PageScroll {
                Nicknames { id: names; prefs: root.prefs; setup: true }
            }
            SpeechSettings {
                shell: root.shell
                setup: true
                onReviewModels: root.step = 1
            }
            PageScroll {
                Section {
                    OptionRow {
                        title: "First input"
                        glyph: "Calibration"
                        Picker {
                            id: start
                            objectName: "setupInput"; Accessible.name: "First input to configure"
                            model: ["Gaze", "Voice", "Whistles", "Hands", "Keyboard"]
                        }
                    }
                    Rectangle { Layout.fillWidth: true; height: 1; color: S.divider }
                    Copy {
                        Layout.fillWidth: true; wrapMode: Text.Wrap; lineHeight: 1.25
                        text: [
                            "Start the camera, check the eye markers, then follow the light across your displays.",
                            "Choose a phrase and test how Ambient hears it. Voice commands use the English model.",
                            "Use your microphone to measure your whistle range and practice a pattern.",
                            "Use the camera to preview gestures and capture custom poses. You’ll need both gaze and hand models.",
                            "Try shortcuts with the camera and microphone off. No desktop actions are sent."
                        ][start.currentIndex] || ""
                    }
                    Copy {
                        Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.dim; size: 13
                        text: "To revisit setup, stop both inputs and open Settings → Devices → Setup wizard."
                    }
                }
            }
        }
        RowLayout {
            visible: root.problem || (!!root.prefs.download && root.step !== 1)
            Layout.fillWidth: true; spacing: 10
            Copy {
                objectName: "setupStatus"
                Layout.fillWidth: true; wrapMode: Text.Wrap; maximumLineCount: 3
                color: root.problem ? S.red : S.accent; size: 13
                text: root.problem ? root.shell.msg.text : S.label(root.prefs.download) + "   ·   " + root.prefs.progress
            }
            ActionButton {
                quiet: true; small: true; glyph: "close"
                help: root.problem ? "Dismiss" : "Cancel download"
                onClicked: desk.action(root.problem ? "dismiss" : "cancel-download")
            }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 16
            ActionButton {
                visible: root.step > 0
                objectName: "setupBack"
                glyph: "back"; text: "Back"; small: root.compact
                onClicked: --root.step
            }
            Copy {
                Layout.fillWidth: true; size: 13; color: S.dim
                text: "Changes save as you go."
            }
            ActionButton {
                id: nextButton
                objectName: "setupNext"
                text: root.last ? "Open calibration" : "Continue"
                small: root.compact; primary: true; glyph: root.last ? "Calibration" : "arrow"
                onClicked: root.next()
            }
        }
    }
}
