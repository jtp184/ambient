import QtQuick
import QtQuick.Layouts
import "Style.js" as S

ColumnLayout {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var opts: prefs.options
    readonly property int tab: shell.settingsIndex
    readonly property bool choosingSound: sound.choosingFile
    spacing: 16

    function jump(section) {
        if (tab === 5) sound.tab = 0
        else if (section === "attention")
            trackingPage.contentY = Math.max(0, Math.min(attention.y, trackingPage.contentHeight - trackingPage.height))
        else if (tab === 0) {
            const position = section === "models" ? localModels.y : section === "displays" ? displays.y : 0
            devicePage.contentY = Math.max(0, Math.min(position, devicePage.contentHeight - devicePage.height))
        }
    }

    Tabs {
        names: ["Devices", "Tracking", "Safety", "Profiles", "Appearance", "Sound"]
        index: root.tab
        onChoose: i => root.shell.settingsIndex = i
    }
    SoundSettings {
        id: sound
        visible: root.tab === 5
        shell: root.shell
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0
    }
    Appearance {
        visible: root.tab === 4
        shell: root.shell
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0
    }
    PageScroll {
        id: devicePage
        visible: root.tab === 0
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0

        Section {
            heading: "Inputs"
            description: root.shell.activeCapture ? "Changing devices stops the affected input." : ""
            gap: 18
            OptionRow {
                id: readiness
                readonly property var step: root.shell.cameraStep
                title: readiness.step.action === "camera" ? "Camera ready" : readiness.step.title
                detail: readiness.step.detail
                glyph: root.prefs.canRequest || readiness.step.action === "camera" ? "check" : "camera"
                ActionButton {
                    visible: !["camera", "devices"].includes(readiness.step.action) && !root.shell.busy
                    objectName: "cameraReadiness"
                    text: readiness.step.button
                    primary: !root.prefs.canRequest && readiness.step.action !== "cancel-download"
                    enabled: root.shell.canTakeStep
                    small: true
                    onClicked: root.shell.followCameraStep()
                }
            }
            DeviceInputs { shell: root.shell }
            ActionButton {
                objectName: "openSetup"
                visible: !root.shell.activeCapture
                text: "Setup wizard"; glyph: "Settings"; small: true
                onClicked: desk.beginSetup()
            }
        }
        Section {
            id: localModels
            heading: "Local models"
            ModelChoices { prefs: root.prefs }
        }
        DisplaySettings { id: displays; prefs: root.prefs }
        Section {
            heading: "Desktop integration"
            OptionRow {
                visible: !root.prefs.linux || !root.prefs.i3Running
                title: root.prefs.linux ? "i3 unavailable" : "Desktop control requires X11"
                detail: "Use i3 with i3-msg on X11 for window and workspace commands."
                glyph: "display"
                ActionButton {
                    objectName: "refreshDesktop"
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
            Repeater {
                model: [["i3-msg", "Window control"], ["playerctl","Media playback"]]
                OptionRow {
                    required property var modelData
                    title: modelData[1]
                    Copy { text: modelData[0] + (root.prefs.tools[modelData[0]] ? " available" : " missing"); color: root.prefs.tools[modelData[0]] ? S.accent : S.amber }
                }
            }
        }
    }

    PageScroll {
        id: trackingPage
        visible: root.tab === 1
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0
        GazeResponse { prefs: root.prefs }
        Section {
            id: attention
            OptionRow {
                title: "Camera mode"
                detail: "Watching tracks gaze. Attentive adds hands. Off stops both inputs."
                Picker {
                    objectName: "level"
                    Accessible.name: "Attention level"
                    model: ["Off", "Watching", "Attentive"]
                    currentIndex: root.prefs.level < 2 ? 0 : Math.min(2, root.prefs.level - 1)
                    onActivated: index => desk.edit("level", [0, 2, 3][index])
                }
            }
        }
    }

    PageScroll {
        visible: root.tab === 2
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0
        Section {
            heading: "Confirmation"
            gap: 14
            OptionRow {
                title: "Confirm spoken commands"
                detail: "Applies to voice commands started by a hotkey."
                Toggle {
                    objectName: "speechConfirm"; Accessible.name: "Confirm spoken commands"
                    checked: root.prefs.voiceConfirm
                    enabled: !root.prefs.voiceConfirm || root.opts.confirm_speech
                    onToggled: desk.edit("desktop.confirm_speech", checked)
                }
            }
            OptionRow {
                visible: root.prefs.triggers.includes("whistle")
                title: "Confirm whistled actions"
                Toggle {
                    objectName: "confirmWhistle"; Accessible.name: "Confirm whistled actions"
                    checked: root.prefs.whistleConfirm
                    enabled: !root.prefs.whistleConfirm || root.opts.confirm_whistle
                    onToggled: desk.edit("desktop.confirm_whistle", checked)
                }
            }
            Rectangle { Layout.fillWidth: true; height: 1; color: S.divider }
            Copy { text: "Permissions"; size: 17; strong: true }
            OptionRow {
                title: "Allow closing windows"
                detail: "Closing can discard unsaved work."
                Toggle {
                    objectName: "allowClose"; Accessible.name: "Allow closing windows"
                    checked: root.opts.allow_close
                    onToggled: desk.edit("desktop.allow_close", checked)
                }
            }
            OptionRow {
                title: "Allow typing"
                detail: "Review the words before sending them to the focused editor."
                Toggle {
                    objectName: "allowTyping"; Accessible.name: "Allow typing"
                    checked: root.opts.allow_typing
                    onToggled: desk.edit("desktop.allow_typing", checked)
                }
            }
            Copy {
                Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub; size: 13
                text: "Typing, closing windows, sending hotkeys, launching apps and running scripts always require approval."
            }
            OptionRow {
                title: "Allow whistles to approve these actions"
                Toggle {
                    objectName: "allowWhistleConfirmation"; Accessible.name: "Allow whistle confirmation for sensitive actions"
                    checked: root.opts.allow_whistle_confirmation
                    onToggled: desk.edit("desktop.allow_whistle_confirmation", checked)
                }
            }
            OptionRow {
                title: "Allow hand poses to approve these actions"
                Toggle {
                    objectName: "allowGestureConfirmation"; Accessible.name: "Allow gesture confirmation for sensitive actions"
                    checked: root.opts.allow_gesture_confirmation
                    onToggled: desk.edit("desktop.allow_gesture_confirmation", checked)
                }
            }
        }
    }
    PageScroll {
        visible: root.tab === 3
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0
        Section {
            description: "New profiles inherit Base. Switching profiles stops both inputs."
            Repeater {
                model: root.prefs.profiles
                OptionRow {
                    required property string modelData
                    title: S.label(modelData)
                    detail: modelData === root.prefs.defaultProfile ? "Starts with Ambient" : ""
                    glyph: root.prefs.profile === modelData ? "check" : "profile"
                    ActionButton {
                        text: root.prefs.profile === modelData ? "Selected" : "Use profile"
                        small: true; enabled: root.prefs.profile !== modelData
                        onClicked: desk.profile(modelData,false)
                    }
                    ActionButton {
                        visible: root.prefs.profile === modelData && root.prefs.defaultProfile !== modelData
                        text: "Make default"; small: true; onClicked: desk.action("default")
                    }
                }
            }
            Rectangle { Layout.fillWidth: true; height: 1; color: S.divider }
            RowLayout {
                Layout.fillWidth: true; spacing: 12
                Field {
                    id: nameInput; objectName: "profileName"
                    Accessible.name: "New profile name"
                    placeholderText: "New profile name"
                    Layout.fillWidth: true; maximumLength: 32
                    onAccepted: if (create.enabled) create.clicked()
                }
                ActionButton {
                    id: create; objectName: "createProfile"
                    glyph: "plus"; text: "Create profile"
                    enabled: nameInput.text.trim().length > 0
                    onClicked: {
                        desk.profile(nameInput.text,true)
                        if (root.prefs.profile === nameInput.text) nameInput.clear()
                    }
                }
            }
        }
        Section {
            heading: "Personal configuration"
            description: root.prefs.path
            RowLayout {
                spacing: 10
                ActionButton {
                    objectName: "reloadSettings"
                    text: "Reload from disk"; small: true; glyph: "refresh"
                    help: "Stop both inputs and apply changes from the file"
                    onClicked: desk.action("reload")
                }
                ActionButton {
                    visible: !root.prefs.saved
                    text: "Create file"; small: true; onClicked: desk.action("init")
                }
                ActionButton { text: "Copy path"; small: true; glyph: "copy"; onClicked: desk.action("copy-path") }
            }
        }
    }
}
