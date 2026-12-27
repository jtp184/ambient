import QtQuick
import QtQuick.Layouts
import "Style.js" as S

ColumnLayout {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var opts: prefs.options
    readonly property int tab: shell.settingsIndex
    readonly property var camIds: ["auto"].concat(prefs.cameras.map(d => d.id))
    readonly property var micNames: ["default"].concat(prefs.microphones.filter(n => n !== "default"))
    spacing: 16

    function jump(section) {
        if (section === "attention")
            trackingPage.contentY = Math.max(0, Math.min(attention.y, trackingPage.contentHeight - trackingPage.height))
        else if (tab === 0) {
            const position = section === "models" ? localModels.y : section === "displays" ? displays.y : 0
            devicePage.contentY = Math.max(0, Math.min(position, devicePage.contentHeight - devicePage.height))
        }
    }

    Tabs {
        names: ["Devices", "Tracking", "Safety", "Profiles", "Appearance", "Speech"]
        index: root.tab
        onChoose: i => root.shell.settingsIndex = i
    }
    SpeechSettings {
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
            description: "Changing devices stops the affected input."
            gap: 18
            OptionRow {
                title: "Camera"
                detail: root.prefs.cameraName || (root.prefs.cameras.length ? "" : "Connect a camera and refresh.")
                glyph: "camera"
                Picker {
                    objectName: "cameraInput"
                    Accessible.name: "Camera"
                    Layout.preferredWidth: Math.min(285, root.width * 0.39)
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
                ActionButton { glyph: "refresh"; help: "Refresh cameras"; quiet: true; small: true; onClicked: desk.action("refresh") }
            }
            OptionRow {
                title: "Capture size"
                detail: root.shell.camera ? "Receiving " + root.prefs.resolution + " at " + root.shell.live.fps + " fps" : "The camera chooses the closest supported size."
                Picker {
                    objectName: "resolution"
                    Accessible.name: "Capture size"
                    model: root.prefs.resolutions.map(s => s.replace("x"," × "))
                    currentIndex: root.prefs.resolutions.indexOf(root.opts.resolution)
                    onActivated: i => desk.edit("desktop.resolution", root.prefs.resolutions[i])
                }
            }
            ScaleRow {
                title: "Tracking rate"
                detail: "Lower the rate to use less CPU."
                key: "desktop.frame_rate"; low: 10; high: 30; step: 1
                current: root.opts.frame_rate; suffix: " fps"
            }
            Rectangle { Layout.fillWidth: true; height: 1; color: S.divider }
            OptionRow {
                title: "Microphone"
                detail: root.shell.micOn ? root.prefs.micName : root.prefs.microphones.length ? "" : "Refresh to list inputs."
                glyph: "mic"
                Picker {
                    objectName: "microphoneInput"
                    Accessible.name: "Microphone"
                    Layout.preferredWidth: Math.min(285, root.width * 0.39)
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
        Section {
            id: localModels
            heading: "Local models"
            description: "Downloads go to " + root.prefs.directory + ". Each file is verified before use."
            gap: 16
            Repeater {
                model: [
                    ["gaze","Eye tracking", "MediaPipe Face Landmarker", "3.8 MB", "eye"],
                    ["voice","English voice control","Silero and Moonshine Base · optional", "289 MB", "voice"],
                    ["speech","Neural reading","Piper LibriTTS-R · optional", "23 MB", "speaker"],
                    ["hands","Hand gestures","Built-in and custom poses", "8.4 MB", "stop"]
                ]
                OptionRow {
                    required property var modelData
                    readonly property string group: modelData[0]
                    readonly property string status: root.prefs.models[group]
                    readonly property bool needsReview: S.needsReview(status)
                    readonly property var problems: root.prefs.modelProblems[group] || {}
                    readonly property bool fetching: group === root.prefs.download
                    title: modelData[1]
                    glyph: modelData[4]
                    detail: {
                        if (fetching) return root.prefs.progress
                        if (!needsReview) return modelData[2]
                        const files = Object.keys(problems).filter(k => problems[k] === status)
                        const hint = status === "unreadable" ? "Check access, then refresh." :
                            "Move changed files out of the model folder, then refresh."
                        return S.label(status) + " · " + files.join(", ") + "\n" + hint
                    }
                    RowLayout {
                        visible: status === "ready"
                        Glyph { name: "check"; color: S.accent; width: 16 }
                        Copy { text: "Ready"; color: S.accent; size: 13; strong: true }
                    }
                    ActionButton {
                        objectName: "model-" + group
                        visible: status !== "ready"
                        enabled: !root.prefs.download || fetching
                        text: fetching ? "Cancel" : needsReview ? "Refresh" : "Get " + modelData[3]
                        glyph: fetching ? "close" : needsReview ? "refresh" : "download"
                        small: true
                        onClicked: desk.action(fetching ? "cancel-download" : needsReview ? "refresh" : "get-" + group)
                    }
                }
            }
        }
        Section {
            id: displays
            heading: "Displays"
            description: root.prefs.layoutOK ? "" : "The connected displays differ from your saved configuration."
            Repeater {
                model: root.prefs.screens
                OptionRow {
                    required property var modelData
                    title: S.label(modelData.label)
                    glyph: "display"
                    Copy { text: modelData.name + "   ·   " + modelData.width + " × " + modelData.height; color: S.sub }
                }
            }
            ActionButton { visible: !root.prefs.layoutOK; text: "Use this layout"; onClicked: desk.action("layout") }
        }
        Section {
            heading: "Desktop integration"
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
        Section {
            heading: "Gaze response"
            gap: 16
            OptionRow {
                title: "Gaze marker"
                detail: "Amber while aiming, mint when settled. The lens always shows a ring."
                Picker {
                    objectName: "markerMode"; Accessible.name: "Gaze marker"
                    model: ["While tracking", "During commands", "Off"]
                    currentIndex: !root.opts.show_marker ? 2 : root.prefs.appearance.marker_on_demand ? 1 : 0
                    onActivated: index => {
                        const show = index !== 2
                        if (show && root.prefs.appearance.marker_on_demand !== (index === 1))
                            desk.edit("appearance.marker_on_demand", index === 1)
                        if (root.opts.show_marker !== show) desk.edit("desktop.show_marker", show)
                    }
                }
            }
            ScaleRow {
                title: "Hold time"
                detail: "Increase this if glances settle too quickly."
                key: "desktop.dwell_ms"; low: 80; high: 1500; step: 20
                current: root.opts.dwell_ms
            }
            ScaleRow {
                title: "Smoothing"
                detail: "More smoothing reduces jitter but adds delay."
                key: "desktop.smoothing_ms"; low: 0; high: 400; step: 10
                current: root.opts.smoothing_ms
            }
            ActionButton {
                text: "Review calibration"; quiet: true; glyph: "Calibration"; small: true; tint: S.accent
                onClicked: root.shell.calibrate(0)
            }
        }
        Section {
            id: attention
            OptionRow {
                title: "Camera mode"
                detail: "Watching tracks gaze. Attentive supports hands. Changes return to Preview. Off stops both inputs."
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
            heading: "Confirmation and timing"
            gap: 18
            OptionRow {
                title: "Confirm spoken commands"
                detail: "Ask before acting on voice commands started by a shortcut. Sensitive actions always ask."
                Toggle {
                    objectName: "speechConfirm"; Accessible.name: "Confirm spoken commands"
                    checked: root.opts.confirm_speech
                    onToggled: desk.edit("desktop.confirm_speech", checked)
                }
            }
            OptionRow {
                visible: root.prefs.triggers.includes("whistle")
                title: "Confirm whistled actions"
                detail: "Ask before acting on a direct whistle. Assign Confirm in Commands → Whistles."
                Toggle {
                    objectName: "confirmWhistle"; Accessible.name: "Confirm whistled actions"
                    checked: root.prefs.whistleConfirm
                    enabled: !root.prefs.whistleConfirm || root.opts.confirm_whistle
                    onToggled: desk.edit("desktop.confirm_whistle", checked)
                }
            }
            ScaleRow {
                title: "Time to start speaking"
                key: "timing.arm_ms"; low: 500; high: Math.max(6000, current); step: 250
                current: root.prefs.timing.arm_ms
            }
            ScaleRow {
                title: "Time to confirm"
                key: "timing.confirm_ms"; low: 1000; high: Math.max(10000, current); step: 500
                current: root.prefs.timing.confirm_ms
            }
        }
        Section {
            heading: "Sensitive actions"
            description: "Typing and closing windows start off. Both require a fresh look at the original window and explicit confirmation."
            OptionRow {
                title: "Allow closing windows"
                detail: "A confirmed close can discard unsaved work."
                Toggle {
                    objectName: "allowClose"; Accessible.name: "Allow closing windows"
                    checked: root.opts.allow_close
                    onToggled: desk.edit("desktop.allow_close", checked)
                }
            }
            OptionRow {
                title: "Allow typing"
                detail: "Review the words before sending them to the focused editor. Some apps ignore synthetic input."
                Toggle {
                    objectName: "allowTyping"; Accessible.name: "Allow typing"
                    checked: root.opts.allow_typing
                    onToggled: desk.edit("desktop.allow_typing", checked)
                }
            }
            OptionRow {
                title: "Custom voice actions"
                detail: "Hotkeys, app launches and saved scripts always ask for confirmation. Whistles and gestures can’t approve them. Scripts run as your user."
                ActionButton { small: true; text: "Manage"; onClicked: root.shell.commandsPage(1) }
            }
        }
    }
    PageScroll {
        visible: root.tab === 3
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0
        Section {
            description: "Changes save automatically to the selected profile. New profiles inherit Base. Switching profiles stops both inputs."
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
            Copy {
                Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.dim; size: 13
                text: root.prefs.saved ? "Reload after editing the file elsewhere. Reloading stops both inputs."
                                       : "Your first edit creates this file automatically."
            }
        }
    }
}
