import QtQuick
import QtQuick.Layouts
import "Style.js" as S

PageScroll {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var voice: prefs.feedback
    readonly property var audio: shell.audio
    readonly property bool neural: voice.engine === "neural"
    readonly property bool loaded: prefs.models.speech === "ready"
    readonly property bool downloading: prefs.download === "speech"
    readonly property string issue: !audio.player ? "Install paplay or aplay for audio." :
        !audio.espeak ? "Install eSpeak NG to enable speech." :
        neural && !loaded ? (S.needsReview(prefs.models.speech) ? "Check the files in Devices." : "Download the neural model to use this voice.") :
        audio.problem
    readonly property bool ready: audio.player && audio.espeak && (!neural || loaded)

    Section {
        edge: Qt.alpha(S.accent, 0.23)
        gap: 16
        RowLayout {
            Layout.fillWidth: true
            spacing: 24
            ColumnLayout {
                Layout.fillWidth: true
                spacing: 6
                Copy {
                    size: 22; strong: true; font.letterSpacing: -0.4
                    text: root.neural ? "Speaker " + root.voice.speaker : "System voice"
                }
                Copy {
                    size: 13; color: S.sub
                    text: root.neural ? "Piper   ·   LibriTTS-R" : "eSpeak NG   ·   No download"
                }
            }
            AudioStrip {
                audio: root.audio
                Layout.fillWidth: true; Layout.preferredWidth: root.width * 0.37
                Layout.minimumWidth: 80; Layout.preferredHeight: 89
            }
            ActionButton {
                objectName: "sampleVoice"
                small: root.shell.narrow
                enabled: root.audio.busy || root.ready
                text: root.audio.busy ? "Stop" : "Listen"
                glyph: root.audio.busy ? "stop" : "play"
                primary: !root.audio.busy
                onClicked: {
                    if (root.audio.busy) desk.playback.stop()
                    else desk.playback.read("Welcome to Ambient. Here is how your voice will sound.")
                }
            }
        }
        Rectangle { Layout.fillWidth: true; height: 1; color: S.divider }
        OptionRow {
            title: "Voice engine"
            detail: root.issue || (root.neural ? "Choose a preset or any speaker from 0 to 903." :
                "For more voices, try the neural model.")
            Picker {
                objectName: "speechEngine"; Accessible.name: "Voice engine"
                model: ["System", "Neural"]
                currentIndex: root.neural ? 1 : 0
                onActivated: i => desk.edit("feedback.engine", i ? "neural" : "system")
            }
        }
        OptionRow {
            visible: root.neural && !root.loaded
            title: "Neural reading"
            detail: root.downloading ? root.prefs.progress : "23 MB download   ·   Verified locally"
            ActionButton {
                objectName: "getSpeech"
                text: root.downloading ? "Cancel" : S.needsReview(root.prefs.models.speech) ? "Review" : "Get model"
                small: true; glyph: root.downloading ? "close" : "download"
                enabled: !root.prefs.download || root.downloading
                onClicked: {
                    if (S.needsReview(root.prefs.models.speech)) root.shell.settings(0)
                    else desk.action(root.downloading ? "cancel-download" : "get-speech")
                }
            }
        }
        RowLayout {
            visible: root.neural
            Layout.fillWidth: true; spacing: 8
            Repeater {
                model: [21, 77, 100, 223, 826]
                ActionButton {
                    required property int modelData
                    objectName: "speaker" + modelData
                    selected: root.voice.speaker === modelData
                    Layout.fillWidth: true; small: true
                    text: modelData; glyph: "voice"
                    Accessible.name: "Speaker " + modelData
                    onClicked: desk.edit("feedback.speaker", modelData)
                }
            }
            Field {
                objectName: "speakerNumber"; Accessible.name: "Speaker number"
                Layout.preferredWidth: 62
                horizontalAlignment: Text.AlignHCenter
                text: root.voice.speaker
                validator: IntValidator { bottom: 0; top: 903 }
                maximumLength: 3
                onEditingFinished: {
                    if (acceptableInput && Number(text) !== root.voice.speaker) desk.edit("feedback.speaker", Number(text))
                }
                onActiveFocusChanged: if (!activeFocus) text = Qt.binding(() => root.voice.speaker)
            }
        }
        ScaleRow {
            title: "Speed"
            current: root.voice.speed; key: "feedback.speed"
            low: 75; high: 150; step: 5; suffix: "%"
        }
        ScaleRow {
            title: "Volume"
            current: root.voice.volume; key: "feedback.volume"
            low: 1; high: 100; step: 1; suffix: "%"
        }
    }
    Section {
        OptionRow {
            title: "Spoken replies"
            glyph: "speaker"
            detail: "Hear short previews, confirmation requests and outcomes. Ambient keeps dictated text and window names out of replies."
            Toggle {
                objectName: "spokenReplies"; Accessible.name: "Spoken replies"
                checked: root.voice.voice === "verbal"
                enabled: checked || root.ready
                onToggled: desk.edit("feedback.voice", checked ? "verbal" : "silent")
            }
        }
        OptionRow {
            title: "Sound cues"
            detail: root.voice.voice === "verbal" ? "Spoken replies take priority." :
                "Play a tone for confirmations, cancellations and completed actions."
            Toggle {
                objectName: "soundCues"; Accessible.name: "Sound cues"
                checked: root.prefs.options.cues
                onToggled: desk.edit("desktop.cues", checked)
            }
        }
        Copy {
            visible: root.voice.voice === "verbal"
            Layout.fillWidth: true; size: 13; color: S.sub; wrapMode: Text.Wrap
            text: "The mic stays on during playback. Speech and whistle detection pause. To interrupt a reply and speak, " + root.shell.commandHint("arm") + "."
        }
    }
}
