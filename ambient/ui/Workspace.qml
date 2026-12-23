import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "Style.js" as S

Item {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var live: shell.live
    readonly property bool ready: prefs.canRequest
    readonly property bool small: height < 480
    readonly property string aim: live.aim
    readonly property bool canPoint: prefs.accuracy.some(a => a.grade === "Pointer")
    readonly property bool canSpeak: shell.hotkeyVoice && shell.voiceReady && !shell.whistlesOnly
    readonly property bool showFeedback: !shell.requesting && !!shell.msg.text
    readonly property var step: shell.cameraStep
    readonly property var prompt: {
        if (!ready) return [step.title, step.detail, step.button, step.glyph]
        if (aim) return [shell.aimLabel + "   ·   " + live.aimSeconds + "s",
            "Look at the target, then press Enter. Esc cancels.", "Cancel", "close"]
        if (live.confirm) return [live.prompt, shell.confirmGuide, "Cancel", "close"]
        if (shell.startingOnce || live.armed || live.listening)
            return [shell.startingOnce ? "Starting mic…" : live.listening ? "Listening…" : shell.armHint,
                (prefs.oneCommand ? "The mic will turn off after this command. " : "") +
                "Look at the target as you start speaking.", "Cancel", "close"]
        if (shell.whistlesOnly) return [prefs.control ? "Control with whistles" : prefs.rehearsing ? "Practice in Preview" : "Preview with whistles",
            prefs.whistle.mode === "glides" ? "Speak once needs voice. Assign bends or melodies for shortcuts without speech." :
                S.whistleSummary(prefs.whistle) + "   ·   Keep looking through the final pause.",
            prefs.control ? "Switch to Preview" : prefs.rehearsing ? "End practice" : "Practice confirming", prefs.control ? "eye" : "target"]
        if (prefs.control) return ["Desktop control is on", "Looking aims. Use a shortcut or arm one voice command to act.", "Switch to Preview", "eye"]
        if (prefs.rehearsing) return ["Practice in Preview",
            (canPoint ? "Try Point or Focus" : "Use Lens, press G") + ", then confirm or cancel. Your desktop stays unchanged.", "End practice", "close"]
        if (!prefs.linux) return ["Preview only", "Desktop control needs an X11 session. You can still try a confirmation.", "Practice confirming", "target"]
        if (!canPoint) return ["Try the precision lens", "Choose Lens, look at a target and press Enter. Press G in the lens to preview a point.", "Practice confirming", "target"]
        return ["Try pointing in Preview", (shell.hasKey("point") ?
            (prefs.options.show_marker && !prefs.appearance.marker_on_demand ? "Wait for the ring to close" : "Hold your gaze still") +
            ", then " + shell.commandHint("point") : "Choose Point, look at a target and press Enter") +
            ". Your pointer stays put.", "Practice confirming", "target"]
    }
    readonly property var actions: ready ? [
        ["point", "Point", "point"],
        ["lens", width < 680 ? "Lens" : "Precision lens", "lens"],
        ["focus", width < 680 ? "Focus" : "Focus window", "focus"],
        ["arm", shell.whistlesOnly ? "Whistles" : !canSpeak ? "Voice setup" :
            shell.voice ? "Speak once" : "One command", "voice"]
    ] : [
        ["setup", "Setup guide", "Setup", "Devices & controls"],
        ["whistles", "Whistles", "voice", "Mic practice"],
        ["notes", "Notes", "Notes", "Type or dictate"]
    ]
    function subtitle(action) {
        const key = action[0]
        if (!ready) return action[3]
        if (key === aim) return "Press Enter"
        if (key === "arm") {
            if (shell.whistlesOnly) return "Shortcuts"
            if (!canSpeak) return "Optional"
            if (!shell.voice) return "Auto mic off"
        }
        if (prefs.disabled.includes(key)) return "Disabled"
        if (key === "point" && !canPoint) return "Lens required"
        const binding = shell.shortKey(key)
        return binding.startsWith("ambient ") ? key === "arm" ? "Arm voice" : "Then Enter" : binding
    }
    function run(key) {
        if (key === "setup") shell.go("Setup")
        else if (key === "whistles" || (key === "arm" && shell.whistlesOnly)) shell.whistles()
        else if (key === "notes") shell.go("Notes")
        else if (key === "arm") {
            if (!shell.hotkeyVoice) shell.settings(3)
            else if (!shell.voiceReady) shell.voiceAction()
            else desk.action(shell.voice ? "arm" : "speak-once")
        } else {
            const verb = key === "point" && !canPoint ? "lens" : key
            desk.action(aim === verb ? "cancel" : "aim-" + verb)
        }
    }

    Flickable {
        anchors.fill: parent
        contentWidth: width; contentHeight: Math.max(height, column.implicitHeight)
        boundsBehavior: Flickable.StopAtBounds
        clip: true
        ScrollBar.vertical: ScrollBar {}
        ColumnLayout {
            id: column
            width: parent.width; height: Math.max(parent.height, implicitHeight)
            spacing: root.small ? 9 : 20
            DisplayMap {
                shell: root.shell
                Layout.fillWidth: true; Layout.fillHeight: true
                Layout.minimumHeight: root.small ? 131 : 165
            }
            RowLayout {
                Layout.fillWidth: true
                spacing: 18
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 6
                    Copy {
                        objectName: "nextTitle"
                        Layout.fillWidth: true
                        text: root.prompt[0]; strong: true; size: root.live.confirm ? 16 : 19
                        wrapMode: Text.Wrap; elide: Text.ElideNone
                        color: root.live.confirm ? S.amber : S.text
                    }
                    Copy {
                        objectName: "nextDetail"
                        Layout.fillWidth: true; wrapMode: Text.Wrap; elide: Text.ElideNone
                        color: !root.showFeedback ? S.sub : root.shell.msg.kind === "error" ? S.red :
                            root.shell.msg.kind === "cancel" ? S.amber : S.accent
                        size: 14
                        text: root.showFeedback ? root.shell.feedback : root.prompt[1]
                    }
                }
                ActionButton {
                    objectName: "workspaceConfirm"
                    visible: root.live.confirm
                    text: "Confirm  " + root.live.remaining.toFixed(1) + "s"
                    small: true; primary: true
                    onClicked: desk.action("confirm")
                }
                ActionButton {
                    objectName: "next"
                    text: root.prompt[2]; glyph: root.prompt[3]
                    small: root.small
                    primary: !root.ready && root.step.action !== "cancel-download" && !root.shell.busy
                    enabled: root.ready || root.shell.canTakeStep
                    onClicked: {
                        if (!root.ready) {
                            if (root.step.action === "profiles") root.shell.settings(3)
                            else if (root.shell.camera) root.shell.go("Calibration")
                            else root.shell.cameraAction(true)
                        }
                        else if (root.shell.requesting) desk.action("cancel")
                        else desk.action(root.prefs.control || root.prefs.rehearsing ? "preview" : "rehearse")
                    }
                }
            }
            Rectangle { Layout.fillWidth: true; height: 1; color: S.divider }
            ColumnLayout {
                Layout.fillWidth: true; spacing: root.small ? 6 : 12
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 14
                    Copy { text: root.ready ? "Quick actions" : "Explore Ambient"; size: 15; strong: true }
                    Copy {
                        Layout.fillWidth: true; color: S.dim; size: 13
                        text: root.ready ? "Point, Lens and Focus wait for Enter." : "No camera needed."
                    }
                    ActionButton {
                        objectName: "seeCommands"
                        text: "All commands"; small: true; quiet: true; tint: S.accent
                        onClicked: root.shell.go("Commands")
                    }
                }
                RowLayout {
                    Layout.fillWidth: true
                    spacing: root.width < 680 ? 7 : 12
                    Repeater {
                        model: root.actions
                        Button {
                            id: quick
                            required property var modelData
                            readonly property string key: modelData[0]
                            readonly property bool aiming: key === root.aim
                            objectName: "quick" + key
                            Layout.fillWidth: true
                            Layout.preferredWidth: 160
                            Layout.preferredHeight: root.small ? 62 : 80
                            Accessible.name: modelData[1] + " · " + root.subtitle(modelData)
                            enabled: !root.ready || (!(root.live.confirm || root.live.listening || root.live.armed ||
                                root.prefs.oneCommand) && !root.prefs.disabled.includes(key) &&
                                !(key === "arm" && root.prefs.mic === "starting"))
                            opacity: enabled ? 1 : 0.52
                            hoverEnabled: true
                            background: Rectangle {
                                radius: 11
                                color: quick.aiming ? S.wash : quick.hovered ? S.raised : S.surface
                                border.color: quick.visualFocus || quick.aiming ? S.accent : quick.hovered ? "#45565b" : S.divider
                            }
                            contentItem: ColumnLayout {
                                spacing: 5
                                RowLayout {
                                    Layout.leftMargin: 7; Layout.rightMargin: 3; Layout.fillWidth: true
                                    spacing: 7
                                    Glyph { name: quick.modelData[2]; color: S.accent; width: 17 }
                                    Copy { Layout.fillWidth: true; text: quick.modelData[1]; size: root.width < 680 ? 12 : 14; strong: true }
                                }
                                Copy {
                                    Layout.leftMargin: 7; Layout.fillWidth: true
                                    text: root.subtitle(quick.modelData)
                                    color: quick.aiming ? S.accent : S.dim; size: 12
                                }
                            }
                            onClicked: root.run(key)
                            HoverHandler { cursorShape: Qt.PointingHandCursor }
                        }
                    }
                }
                RowLayout {
                    visible: root.ready
                    Layout.fillWidth: true
                    spacing: 6
                    Copy { Layout.fillWidth: true; size: 13; color: S.sub; text: "Microphone" }
                    ActionButton {
                        objectName: "inputOff"; text: "Mic off"; small: true; quiet: true
                        selected: root.prefs.mic === "off"; glyph: "muted"
                        onClicked: desk.action("mic-off")
                    }
                    ActionButton {
                        objectName: "inputWhistles"; small: true; quiet: true
                        text: root.shell.whistlesEnabled ? "Whistles only" : "Set up whistles"
                        selected: root.shell.whistlesOnly
                        enabled: !root.shell.requesting && !root.shell.audio.blocked
                        onClicked: if (root.shell.whistlesEnabled) desk.action("use-whistles"); else root.shell.whistles(true)
                    }
                    ActionButton {
                        objectName: "inputVoice"; small: true; quiet: true
                        text: !root.shell.voiceReady ? "Set up voice" : root.shell.whistlesEnabled ? "Voice + whistles" :
                            root.shell.voice ? "Voice on" : "Start voice"
                        selected: root.shell.voice && !root.prefs.oneCommand
                        enabled: !root.shell.requesting && !root.shell.audio.blocked
                        help: "Keep the microphone on between commands. Arm to speak."
                        onClicked: if (root.shell.voiceReady) desk.action("use-voice"); else root.shell.settings(0, "models")
                    }
                }
            }
        }
    }
}
