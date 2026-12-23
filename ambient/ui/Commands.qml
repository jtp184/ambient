import QtQuick
import QtQuick.Layouts
import QtQuick.Controls.Basic
import "Style.js" as S

ColumnLayout {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property int tab: shell.commandIndex
    readonly property var hotkeys: [
        ["toggle", "Hide or show panel", "Keep a small dock on screen while using other apps. Ctrl+H also hides the active panel.", "dock"],
        ["point", "Move pointer", "Move to your gaze without clicking.", "point"],
        ["lens", "Precision lens", "Enlarge one frozen area. Press Z again for up to 16×, then G to point or F to focus. Esc closes it.", "lens"],
        ["focus", "Focus window", "Select the i3 window under your gaze.", "focus"],
        ["display", "Focus display", "Activate the display you’re looking at.", "display"],
        ["arm", "Speak once", "Start one command with the microphone on.", "mic"],
        ["confirm", "Confirm", "Look at the original target and confirm before time runs out.", "check"],
        ["cancel", "Cancel", "Dismiss a command or close the lens.", "close"],
        ["mic-off", "Turn off mic", "Stop voice and whistles. Keep gaze tracking on.", "mic"],
        ["preview", "Return to Preview", "Cancel any request and turn off desktop actions. Keep your inputs on.", "eye"],
        ["stop", "Stop all", "Turn off the camera and microphone. Return to Preview.", "stop"]
    ]
    readonly property var labels: prefs.screens.map(s => s.label)
    readonly property var directions: labels.filter(l => ["left","center","right"].includes(l))
    readonly property string sampleDisplay: directions[0] || ""
    readonly property var spoken: [
        ["point here","Move your pointer", "point"],
        ["focus on this window","Focus the window you’re looking at", "focus"],
        ["focus " + sampleDisplay, "Switch to a named display", "focus"],
        ["move this to the " + sampleDisplay, "Move the gazed window to another display", "move"],
        ["workspace three","Switch workspaces by number, one to ten", "workspace"],
        ["move the page up","Scroll up at your gaze", "scroll"],
        ["move the page down","Scroll down at your gaze", "scroll"],
        ["pause","Pause or play media via playerctl", "pause"],
        ["type hello","Enter a short phrase in the focused editor", "type"],
        ["close","Close the gazed window", "close"]
    ].filter((c, i) => (i !== 2 || sampleDisplay) && (i !== 3 || (sampleDisplay && labels.length > 1)))
    readonly property var groups: ["phrases", "outputs", "workspaces"]
    function showLiveWhistles() { whistlePage.showLive() }
    readonly property var aliases: {
        let entries = []
        for (const group of groups) {
            const table = prefs.vocabulary[group] || {}
            for (const key of Object.keys(table)) {
                const explicit = (prefs.explicit[group] || {})[key] !== undefined
                entries.push({group, key, target: table[key], explicit})
            }
        }
        return entries
    }
    function locked(action) {
        return prefs.disabled.includes(action) || (action === "close" && !prefs.options.allow_close) || (action === "type" && !prefs.options.allow_typing)
    }
    function targets(group) {
        if (group === "outputs") return labels
        if (group === "workspaces") return Array.from({length:10}, (_,i) => String(i+1))
        let items = ["point here", "focus here", "play", "pause", "scroll up", "scroll down", "close"]
        for (const d of directions) {
            items.push("focus " + d)
            if (labels.length > 1) items.push("move this to the " + d)
        }
        for (let i=1; i<=10; i++) items.push("workspace " + i)
        return items
    }
    spacing: 16
    Tabs { names: ["Keyboard", "Voice", "Whistles", "Custom phrases"]; index: root.tab; onChoose: i => root.shell.commandIndex = i }
    PageScroll {
        Layout.fillWidth: true
        Layout.fillHeight: true
        Layout.minimumHeight: 0
        onVisibleChanged: contentY = 0
        visible: root.tab === 0
        Section {
            gap: 13
            OptionRow {
                title: "Desktop shortcuts"
                detail: "Available across X11 while your camera is on. Preview shows each request without changing the desktop."
                Toggle {
                    Accessible.name: "Desktop shortcuts"
                    checked: root.prefs.options.shortcuts
                    onToggled: desk.edit("desktop.shortcuts", checked)
                }
            }
            OptionRow {
                visible: root.prefs.options.shortcuts
                title: "Modifier keys"
                Picker {
                    Accessible.name: "Modifier keys"
                    model: root.prefs.modifiers
                    currentIndex: model.indexOf(root.prefs.options.modifiers)
                    onActivated: index => desk.edit("desktop.modifiers", model[index])
                }
            }
        }
        Section {
            gap: 12
            Repeater {
                model: root.hotkeys
                ColumnLayout {
                    required property int index
                    required property var modelData
                    readonly property string action: modelData[0]
                    Layout.fillWidth: true; spacing: 11
                    Rectangle { visible: index > 0; Layout.fillWidth: true; height: 1; color: S.divider }
                    OptionRow {
                        title: modelData[1]
                        detail: root.prefs.conflicts.includes(action) ? "Shortcut taken. Change the modifier keys or use this command." : modelData[2]
                        glyph: modelData[3]
                        Row {
                            spacing: 5
                            Repeater {
                                model: root.prefs.keysAvailable && root.prefs.options.shortcuts && !root.prefs.conflicts.includes(action)
                                    ? root.prefs.shortcuts[action].replace("Return", "Enter").replace("Escape", "Esc").split("+")
                                    : ["ambient control " + action]
                                Rectangle {
                                    required property string modelData
                                    width: key.implicitWidth + 17; height: 29
                                    color: S.raised; border.color: "#39434d"; radius: 6
                                    Copy { id: key; anchors.centerIn: parent; text: modelData; color: S.sub; size: 12; strong: true }
                                }
                            }
                        }
                    }
                }
            }
        }
        Copy { Layout.fillWidth: true; text: "The precision lens keeps a single screen crop in memory until it closes."; color: S.dim; size: 13; wrapMode: Text.Wrap }
    }
    PageScroll {
        Layout.fillWidth: true; Layout.fillHeight: true
        Layout.minimumHeight: 0
        visible: root.tab === 1
        Section {
            OptionRow {
                title: "Arm, look, then speak"
                detail: !root.shell.hotkeyVoice ? "Key and button activation are off in this profile. Check your profile or use a whistle assigned to Speak once." :
                    root.shell.whistlesOnly ? "Whistles only skips speech recognition. Turn off the mic, then try One command." :
                    !root.shell.voiceReady ? "Get the English model once. The microphone stays off during setup." :
                    !root.prefs.canRequest ? "Start the camera and save a usable calibration. You can dictate in Notes without a camera." :
                    (root.shell.voice ? "Choose Speak once or " + root.shell.commandHint("arm") + ". " :
                    "One command starts the mic and turns it off afterward. ") +
                    "Wait for “Speak now”, look at the target and start within " + root.prefs.timing.arm_ms/1000 + " seconds."
                glyph: "voice"
                ActionButton {
                    objectName: "voiceCommand"
                    small: true
                    text: root.shell.requesting ? "Cancel" : !root.shell.hotkeyVoice ? "Profiles" :
                        root.shell.whistlesOnly ? "Mic off" : !root.shell.voiceReady ? "Set up voice" :
                        !root.prefs.canRequest ? "Camera setup" : root.shell.voice ? "Speak once" : "One command"
                    enabled: root.shell.requesting || (!root.shell.audio.blocked && root.prefs.mic !== "starting")
                    onClicked: {
                        if (root.shell.requesting) desk.action("cancel")
                        else if (!root.shell.hotkeyVoice) root.shell.settings(3)
                        else if (root.shell.whistlesOnly || !root.shell.voiceReady) root.shell.voiceAction()
                        else if (!root.prefs.canRequest) root.shell.go("Setup")
                        else desk.action(root.shell.voice ? "arm" : "speak-once")
                    }
                }
            }
            Copy {
                Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13
                text: root.shell.startingOnce ? "Starting the microphone…" : root.shell.live.armed ? root.shell.armHint :
                    root.shell.live.listening ? "Listening…" :
                    "If asked, look back and confirm with " + root.shell.shortKey("confirm") + ". Cancel with " + root.shell.shortKey("cancel") + "."
                color: root.shell.requesting ? S.accent : S.sub
            }
        }
        Section {
            heading: "Spoken commands"
            gap: 16
            Repeater {
                model: root.spoken
                RowLayout {
                    required property var modelData
                    Layout.fillWidth: true
                    spacing: 16
                    Copy {
                        Layout.preferredWidth: root.width < 700 ? 190 : 250
                        wrapMode: Text.Wrap; color: S.accent; strong: true
                        text: "“" + S.label(modelData[0]) + "”"
                    }
                    Copy { Layout.fillWidth: true; wrapMode: Text.Wrap; text: modelData[1]; color: S.sub }
                    Copy { visible: root.locked(modelData[2]); text: "Locked"; size: 12; color: S.amber }
                }
            }
            ActionButton { text: "Action permissions"; small: true; glyph: "shield"; onClicked: root.shell.settings(2) }
        }
    }
    Whistles {
        id: whistlePage
        shell: root.shell
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0
        visible: root.tab === 2
    }
    PageScroll {
        Layout.fillWidth: true; Layout.fillHeight: true
        Layout.minimumHeight: 0
        visible: root.tab === 3
        Section {
            heading: "Add a spoken shortcut"
            description: "Choose a phrase, a display nickname or a workspace name. The same confirmation rules apply to every shortcut."
            RowLayout {
                spacing: 10; Layout.fillWidth: true
                Picker {
                    id: kind; objectName: "aliasKind"
                    Accessible.name: "Shortcut type"
                    implicitWidth: 140; model: ["Phrase", "Display", "Workspace"]
                    onActivated: target.currentIndex = 0
                }
                Field {
                    id: alias; objectName: "alias"
                    Accessible.name: "Spoken name"
                    Layout.fillWidth: true
                    maximumLength: 64
                    placeholderText: ["Take five", "Big screen", "Research"][kind.currentIndex]
                    onAccepted: if (add.enabled) add.clicked()
                }
                Glyph { name: "arrow"; width: 17 }
                Picker {
                    id: target; objectName: "aliasTarget"
                    Accessible.name: "Command or destination"
                    implicitWidth: root.width > 690 ? 222 : 155
                    model: root.targets(root.groups[kind.currentIndex])
                }
                ActionButton {
                    id: add; objectName: "addAlias"
                    primary: true; text: "Add"; glyph: "plus"
                    enabled: alias.text.trim().length > 0 && !!target.currentText
                    onClicked: {
                        if (desk.alias(root.groups[kind.currentIndex], alias.text, target.currentText)) alias.clear()
                    }
                }
            }
            Copy {
                Layout.fillWidth: true; color: S.dim; size: 13; wrapMode: Text.Wrap
                text: "Say “" + ["", "focus ", "workspace "][kind.currentIndex] + (alias.text.trim() || alias.placeholderText) + "”"
            }
        }
        Section {
            heading: "Shortcuts in " + S.label(root.prefs.profile)
            description: root.aliases.length ? "" : "Your shortcuts will appear here. Base shortcuts carry over to every profile."
            Repeater {
                model: root.aliases
                RowLayout {
                    required property var modelData
                    Layout.fillWidth: true; spacing: 14
                    Copy { Layout.fillWidth: true; Layout.preferredWidth: 220; wrapMode: Text.Wrap; text: modelData.key; color: S.accent }
                    Glyph { name: "arrow"; width: 17 }
                    Copy {
                        Layout.fillWidth: true; Layout.preferredWidth: 240; wrapMode: Text.Wrap
                        text: modelData.group === "workspaces" ? "Workspace " + modelData.target :
                              modelData.group === "outputs" ? S.label(modelData.target) + " display" : modelData.target
                    }
                    ActionButton {
                        visible: modelData.explicit; glyph: "close"; help: "Remove shortcut"; small: true; quiet: true
                        onClicked: desk.alias(modelData.group, modelData.key, "")
                    }
                    Copy { visible: !modelData.explicit; text: "From Base"; color: S.dim; size: 12 }
                }
            }
        }
    }
}
