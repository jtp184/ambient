import QtQuick
import QtQuick.Layouts
import "Style.js" as S

PageScroll {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var step: shell.cameraStep
    readonly property bool ready: prefs.canRequest
    readonly property bool voice: shell.voiceReady
    readonly property bool hands: prefs.models.hands === "ready"
    onVisibleChanged: if (visible) contentY = 0

    Section {
        heading: "Gaze and desktop control"
        description: "Try the camera on its own. Add voice, whistles or gestures when you need them."
        gap: 18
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
                onClicked: if (root.step.action === "profiles") root.shell.settings(3); else if (root.shell.camera) root.shell.go("Calibration"); else root.shell.cameraAction(true)
            }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: S.divider }
        OptionRow {
            title: root.prefs.rehearsing ? "Practicing confirmations" : "Try a command in Preview"
            detail: root.prefs.control ? "Switch to Preview to rehearse without changing the desktop." :
                !root.ready ? "Save a Pointer or Window result first. Then practice a command and its confirmation." :
                root.prefs.accuracy.some(a => a.grade === "Pointer") ?
                    "Choose Point in the Workspace, look at a target and press Enter. Practice adds a confirmation without moving the pointer." :
                    "Choose Lens, look at a target and press Enter. Look inside the lens and press G to practice pointing."
            glyph: "target"
            ActionButton {
                objectName: "setupRehearse"
                text: root.prefs.rehearsing ? "Go to Workspace" : root.prefs.control ? "Switch to Preview" : "Practice confirming"
                small: true
                enabled: root.ready && !root.shell.requesting
                onClicked: {
                    if (root.prefs.control) desk.action("preview")
                    else {
                        if (!root.prefs.rehearsing) desk.action("rehearse")
                        root.shell.go("Workspace")
                    }
                }
            }
        }
        OptionRow {
            title: root.prefs.control ? "Control is on" : "Control is a separate choice"
            detail: !root.prefs.linux ? "Use an X11 session for desktop actions. Notes and whistle practice still work here." :
                root.prefs.control ? "Return to Preview to keep your inputs running. Stop all turns both off." :
                "When you’re ready, select Control at the top of the panel. Permission ends when you stop the camera."
            glyph: root.prefs.control ? "point" : "shield"
        }
    }

    Section {
        heading: "Optional inputs"
        description: "Notes and whistle practice work without a webcam. Desktop commands use a checked gaze target."
        gap: 18
        OptionRow {
            title: "Voice commands and Notes"
            glyph: "voice"
            detail: root.voice ? "One command turns the mic off after you speak. Start voice keeps it on between commands." :
                "Get the English model for commands and dictation. You can type in Notes now."
            ActionButton {
                objectName: "setupNotes"
                text: "Notes"; small: true; quiet: true; tint: S.accent
                onClicked: root.shell.go("Notes")
            }
            ActionButton {
                objectName: "setupVoice"
                text: root.voice ? "Voice guide" : root.prefs.download === "voice" ? "Cancel" :
                    S.needsReview(root.prefs.models.voice) ? "Review files" : "Get 289 MB"
                small: true
                enabled: root.voice || !root.prefs.download || root.prefs.download === "voice"
                onClicked: {
                    if (root.voice) { root.shell.commandIndex = 1; root.shell.go("Commands") }
                    else if (root.prefs.download === "voice") desk.action("cancel-download")
                    else if (S.needsReview(root.prefs.models.voice)) root.shell.settings(0, "models")
                    else desk.action("get-voice")
                }
            }
        }
        OptionRow {
            title: "Whistles"
            glyph: "mic"
            detail: root.shell.whistlesEnabled ? S.whistleSummary(root.prefs.whistle) :
                "Practice glides or tunes with the mic alone. No model download needed."
            ActionButton {
                objectName: "setupWhistles"
                text: "Whistle guide"; small: true
                onClicked: root.shell.whistles()
            }
        }
        OptionRow {
            title: "Hand gestures"
            glyph: "hand"
            detail: root.prefs.hands ? "Open palm cancels. " + (root.prefs.options.confirm_gesture ?
                "Hold one thumb up to confirm an ordinary command." : "Turn on thumbs-up confirmation in Tracking if you like.") :
                root.hands ? "Choose Attentive in Tracking. Add an open palm to cancel or a held thumb to confirm." :
                "Get the hand model, then choose Attentive in Tracking. Hands share the gaze camera."
            ActionButton {
                objectName: "setupHands"
                text: root.hands ? "Tracking" : root.prefs.download === "hands" ? "Cancel" :
                    S.needsReview(root.prefs.models.hands) ? "Review files" : "Get 8.4 MB"
                small: true
                enabled: root.hands || !root.prefs.download || root.prefs.download === "hands"
                onClicked: {
                    if (root.hands) root.shell.settings(1, "attention")
                    else if (root.prefs.download === "hands") desk.action("cancel-download")
                    else if (S.needsReview(root.prefs.models.hands)) root.shell.settings(0, "models")
                    else desk.action("get-hands")
                }
            }
        }
        OptionRow {
            title: "Spoken replies"
            glyph: "speaker"
            detail: root.shell.audio.espeak && root.shell.audio.player ?
                "Listen to a sample and choose whether to hear command feedback." :
                "Install eSpeak NG and either paplay or aplay for reading aloud."
            ActionButton { text: "Speech"; small: true; onClicked: root.shell.settings(5) }
        }
    }

    Section {
        heading: "Desktop checks"
        description: "Ambient " + root.prefs.version + "   ·   Refresh checks files, connected cameras and displays. Inputs stay closed if they’re off."
        gap: 17
        OptionRow {
            title: root.prefs.linux ? "X11 desktop" : "Desktop control unavailable"
            detail: root.prefs.i3Running ? "i3 is responding. Window, display and workspace commands are available." :
                "Run i3 with i3-msg on X11 for window, display and workspace commands."
            glyph: "display"
            ActionButton { objectName: "setupRefresh"; text: "Refresh"; glyph: "refresh"; small: true; onClicked: desk.action("refresh") }
        }
        OptionRow {
            title: "Keyboard shortcuts"
            detail: !root.prefs.options.shortcuts ? "Disabled. Use the Workspace buttons or your i3 bindings." :
                !root.prefs.keysAvailable ? "Global keys need X11. Use Workspace actions or your i3 bindings." :
                root.prefs.conflicts.length ? "Some keys are taken. Check the list and choose another modifier." :
                !root.shell.camera ? "Start the camera to check for conflicts." : "Registered while the camera is on."
            glyph: "Commands"
            ActionButton {
                text: "Keyboard"; small: true
                onClicked: { root.shell.commandIndex = 0; root.shell.go("Commands") }
            }
        }
        OptionRow {
            title: "Work in the background"
            glyph: "dock"
            detail: "Hide the panel with Ctrl+H. Choose Quiet background to keep the idle ring out of other apps."
            ActionButton { objectName: "setupAppearance"; text: "Appearance"; small: true; onClicked: root.shell.settings(4) }
        }
        OptionRow {
            title: "Devices and models"
            detail: "Change inputs, review displays and check local files. Run ambient doctor in a terminal for more detail."
            glyph: "Settings"
            ActionButton { objectName: "setupDevices"; text: "Devices"; small: true; onClicked: root.shell.settings(0) }
        }
    }
}
