import QtQuick
import QtQuick.Layouts
import QtQuick.Dialogs
import "Style.js" as S

ColumnLayout {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var audio: shell.audio
    readonly property var sounds: desk.playback.sounds
    readonly property bool choosingFile: file.visible
    property int tab: 0
    spacing: 12

    Tabs {
        names: ["Speech", "Cues"]
        index: root.tab
        prefix: "audio"
        onChoose: i => root.tab = i
    }
    SpeechSettings {
        onReviewModels: root.shell.settings(0, "models")
        shell: root.shell
        visible: root.tab === 0
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0
    }
    PageScroll {
        visible: root.tab === 1
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0
        Section {
            gap: 10
            OptionRow {
                title: "Sound cues"
                glyph: "speaker"
                detail: !root.audio.player ? "Install paplay or aplay to play audio." :
                    root.prefs.feedback.voice === "verbal" ? "Spoken replies take priority when available." :
                    !root.prefs.options.cues ? "You can preview sounds while cues are off." : ""
                Toggle {
                    objectName: "soundCues"; Accessible.name: "Sound cues"
                    checked: root.prefs.options.cues
                    onToggled: desk.edit("desktop.cues", checked)
                }
            }
            ScaleRow {
                title: "Cue volume"
                current: root.prefs.cues.volume; key: "cues.volume"
                low: 1; high: 100; step: 1; suffix: "%"
            }
            OptionRow {
                title: "Built-in sound style"
                detail: "Use the play buttons below to listen. Your WAV files keep their original sound."
                Picker {
                    objectName: "cueStyle"
                    Accessible.name: "Built-in sound style"
                    Layout.preferredWidth: Math.min(230, root.width * 0.35)
                    model: desk.playback.styles.map(S.label)
                    currentIndex: desk.playback.styles.indexOf(root.prefs.cues.style)
                    onActivated: i => desk.edit("cues.style", desk.playback.styles[i])
                }
            }
            Copy {
                objectName: "cueProblem"
                visible: !!text
                text: root.audio.cueProblem; size: 13; color: S.red
                Layout.fillWidth: true; wrapMode: Text.Wrap
            }
            Rectangle { Layout.fillWidth: true; height: 1; color: S.divider }
            Repeater {
                model: desk.playback.events
                RowLayout {
                    id: row
                    required property var modelData
                    readonly property string event: modelData.key
                    readonly property string sound: root.prefs.cues.sounds[event] || modelData.sound
                    readonly property bool local: sound.startsWith("/")
                    readonly property bool playing: root.audio.kind === "sample-" + event
                    Layout.fillWidth: true; spacing: 10
                    Toggle {
                        objectName: "cueEnabled-" + row.event
                        Accessible.name: row.modelData.name
                        checked: root.prefs.cues.enabled[row.event] ?? row.modelData.enabled
                        onToggled: desk.edit("cues.enabled." + row.event, checked)
                    }
                    Copy {
                        text: row.modelData.name; strong: true
                        Layout.fillWidth: true; wrapMode: Text.Wrap
                    }
                    Picker {
                        objectName: "cueSound-" + row.event
                        Accessible.name: "Sound for " + row.modelData.name
                        Layout.preferredWidth: Math.min(230, root.width * 0.35)
                        model: root.sounds.map(s => s.name + (s.key === row.modelData.sound ? " (default)" : ""))
                               .concat(row.local ? [row.sound.split("/").pop()] : []).concat(["Choose WAV…"])
                        function selectedIndex() {
                            return row.local ? root.sounds.length : root.sounds.findIndex(s => s.key === row.sound)
                        }
                        currentIndex: selectedIndex()
                        onActivated: i => {
                            if (i === count - 1) {
                                file.event = row.event
                                file.open()
                            } else if (i < root.sounds.length) {
                                desk.edit("cues.sounds." + row.event, root.sounds[i].key)
                            }
                            currentIndex = Qt.binding(selectedIndex)
                        }
                    }
                    ActionButton {
                        objectName: "cuePreview-" + row.event
                        help: (row.playing ? "Stop " : "Preview ") + row.modelData.name.toLowerCase()
                        glyph: row.playing ? "stop" : "play"; small: true
                        selected: row.playing
                        enabled: root.audio.player && !root.shell.requesting
                        onClicked: {
                            if (row.playing) desk.playback.stop()
                            else desk.playback.previewCue(row.event)
                        }
                    }
                }
            }
            ActionButton {
                visible: root.prefs.customCues
                objectName: "resetCues"
                text: root.prefs.profile === "base" ? "Restore default cues" : "Use Base cues"
                glyph: "undo"; small: true; quiet: true
                onClicked: restore.open()
                Prompt {
                    id: restore
                    heading: "Reset sound cues?"
                    Copy {
                        Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub
                        text: "Reset sounds, style, volume and event switches for " + S.label(root.prefs.profile) + "?"
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        Item { Layout.fillWidth: true }
                        ActionButton { text: "Cancel"; small: true; onClicked: restore.close() }
                        ActionButton {
                            objectName: "restoreCues"; text: "Reset"; primary: true; small: true
                            onClicked: { restore.close(); desk.resetCues() }
                        }
                    }
                }
            }
        }
    }
    FileDialog {
        id: file
        property string event: ""
        title: "Choose a WAV sound up to 3 seconds long"
        nameFilters: ["PCM audio (*.wav *.WAV)"]
        onAccepted: desk.playback.chooseCue(event, selectedFile)
    }
}
