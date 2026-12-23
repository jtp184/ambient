import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "Style.js" as S

ColumnLayout {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var options: prefs.notes
    readonly property var audio: shell.audio
    readonly property bool recording: shell.dictating
    readonly property bool ready: prefs.models.voice === "ready"
    readonly property bool fetching: prefs.download === "voice"
    readonly property bool selection: editor.selectionStart !== editor.selectionEnd
    readonly property string passage: selection ? editor.selectedText : editor.text
    readonly property bool canRead: audio.player && audio.espeak &&
        (prefs.feedback.engine !== "neural" || prefs.models.speech === "ready")
    readonly property bool shortView: shell.height < 650
    spacing: shortView ? 10 : 16

    Connections {
        target: desk.notes
        function onTranscribed(text, lineBreak) {
            if (!root.visible || !root.recording) return
            const gap = !editor.length || /\s$/.test(editor.text) ? "" : lineBreak ? "\n" : " "
            editor.insert(editor.length, gap + text)
            editor.cursorPosition = editor.length
        }
    }

    Section {
        inset: root.shortView ? 14 : 20
        gap: 10
        edge: root.recording ? S.accent : S.divider
        RowLayout {
            Layout.fillWidth: true; spacing: 12
            ColumnLayout {
                Layout.fillWidth: true; spacing: 4
                Copy {
                    Layout.fillWidth: true; size: 17; strong: true
                    color: root.recording ? S.accent : S.text
                    text: root.recording ? (root.shell.live.finishing ? "Finishing…" :
                        root.shell.micOn ? "Listening   ·   " + root.shell.live.noteSeconds + "s" : "Starting mic…") :
                        "English dictation"
                }
                Copy {
                    Layout.fillWidth: true; wrapMode: Text.Wrap
                    color: S.sub; size: 13
                    text: root.recording ? "Finish to keep the last phrase. Esc discards it." :
                        root.fetching ? root.prefs.progress :
                        !root.ready ? "Use the local voice model or type below." :
                        root.prefs.mic !== "off" ? "Dictation takes over the mic and turns it off when done." :
                        "Speech goes into this draft. Commands stay off during dictation."
                }
            }
            ActionButton {
                objectName: "dictationOptions"; glyph: "Settings"; quiet: true
                small: root.shell.narrow; help: "Dictation settings"
                enabled: !root.recording; onClicked: optionsPopup.open()
            }
            ActionButton {
                objectName: "dictate"
                small: root.shell.narrow
                glyph: root.recording ? "check" : root.ready ? "mic" : "download"
                primary: true
                text: root.recording ? (root.shell.micOn ? "Finish" : "Cancel") :
                    root.fetching ? "Cancel" : S.needsReview(root.prefs.models.voice) ? "Review files" :
                    !root.ready ? "Get 289 MB" : "Dictate"
                enabled: !root.shell.live.finishing && !root.audio.blocked &&
                         (root.ready || !root.prefs.download || root.fetching)
                onClicked: {
                    if (root.recording) desk.notes.finish()
                    else if (root.fetching) desk.action("cancel-download")
                    else if (S.needsReview(root.prefs.models.voice)) root.shell.settings(0)
                    else if (!root.ready) desk.action("get-voice")
                    else desk.notes.start()
                }
            }
        }
        RowLayout {
            Layout.fillWidth: true; spacing: 6
            ActionButton {
                objectName: "onePhrase"; text: "One phrase"; small: true
                selected: !root.options.continuous; quiet: true
                enabled: !root.recording
                onClicked: desk.edit("notes.continuous", false)
            }
            ActionButton {
                objectName: "continuousNotes"; text: "Up to " + root.options.duration_s + "s"; small: true
                selected: root.options.continuous; quiet: true
                enabled: !root.recording
                onClicked: desk.edit("notes.continuous", true)
            }
            Item { Layout.fillWidth: true }
            Copy {
                size: 12; color: S.dim
                text: root.options.break_lines ? "New line per phrase" : "Join phrases"
            }
        }
    }

    Rectangle {
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 100
        radius: 15; color: S.surface; border.color: editor.activeFocus ? Qt.alpha(S.accent,0.46) : S.divider
        ColumnLayout {
            anchors.fill: parent; anchors.margins: root.shortView ? 12 : 20
            spacing: 12
            RowLayout {
                Layout.fillWidth: true; spacing: 8
                Glyph { name: "Notes"; width: 17; color: S.accent }
                Copy { strong: true; text: "Draft" }
                Copy {
                    size: 13; color: S.dim
                    text: "   ·   In memory until cleared or quit"
                }
                Item { Layout.fillWidth: true }
                Copy { size: 13; color: S.dim; text: editor.length + " characters" }
            }
            ScrollView {
                Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 24
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff
                clip: true
                TextArea {
                    id: editor
                    objectName: "draft"; Accessible.name: "Draft"
                    textFormat: TextEdit.PlainText
                    wrapMode: TextEdit.Wrap
                    placeholderText: "Dictate, type or paste something to read aloud…"
                    placeholderTextColor: S.dim
                    background: null
                    font.family: S.font; font.pixelSize: 17
                    color: S.text; selectionColor: S.accent; selectedTextColor: S.ink
                    selectByMouse: true; persistentSelection: true
                    inputMethodHints: Qt.ImhNoPredictiveText | Qt.ImhSensitiveData | Qt.ImhMultiLine
                    padding: 3
                }
            }
            Rectangle { height: 1; color: S.divider; Layout.fillWidth: true }
            RowLayout {
                Layout.fillWidth: true; spacing: 5
                ActionButton {
                    objectName: "readDraft"; small: true
                    glyph: root.audio.busy ? "stop" : "speaker"
                    text: root.audio.busy ? "Stop" : !root.canRead ? "Set up voice" : root.selection ? "Read selection" : "Read aloud"
                    enabled: !root.recording && (root.audio.busy || !root.canRead || !!root.passage.trim())
                    onClicked: {
                        if (root.audio.busy) desk.playback.stop()
                        else if (!root.canRead) root.shell.settings(5)
                        else desk.playback.read(root.passage)
                    }
                }
                ActionButton {
                    objectName: "voiceSettings"; glyph: "Settings"; help: "Speech settings"
                    enabled: !root.recording; small: true; quiet: true
                    onClicked: root.shell.settings(5)
                }
                AudioStrip {
                    Layout.fillWidth: true; Layout.preferredHeight: 36
                    Layout.leftMargin: 8; Layout.rightMargin: 8
                    audio: root.audio
                }
                ActionButton {
                    objectName: "undoDraft"; glyph: "undo"; small: true; quiet: true
                    enabled: editor.canUndo && !root.recording; help: "Undo"
                    onClicked: editor.undo()
                }
                ActionButton {
                    objectName: "copyDraft"; glyph: "copy"; small: true; quiet: true
                    text: root.shell.narrow ? "" : root.selection ? "Copy selection" : "Copy"
                    help: root.selection ? "Copy selection" : "Copy draft"
                    enabled: !!root.passage
                    onClicked: desk.notes.copy(root.passage)
                }
                ActionButton {
                    objectName: "clearDraft"; glyph: "close"; text: "Clear"; small: true; quiet: true
                    enabled: editor.length > 0 && !root.recording
                    onClicked: {
                        if (root.audio.kind === "reading") desk.playback.stop()
                        editor.text = ""
                    }
                }
            }
        }
    }

    Prompt {
        id: optionsPopup
        width: Math.min(root.shell.width - 54, 565)
        heading: "Dictation settings"
        ScaleRow {
            title: "Pause between phrases"
            key: "notes.note_pause_ms"; low: 256; high: 1280; step: 32; current: root.options.note_pause_ms
        }
        ScaleRow {
            title: "Session length"
            key: "notes.duration_s"; low: 15; high: 120; step: 5
            current: root.options.duration_s; suffix: " s"
        }
        OptionRow {
            title: "New line after each phrase"
            Toggle {
                Accessible.name: "New line after each phrase"
                checked: root.options.break_lines
                onToggled: desk.edit("notes.break_lines", checked)
            }
        }
        Copy {
            Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13; color: S.sub
            text: "One phrase stops after a pause or 15 seconds. Switching apps or leaving Notes stops dictation and discards unfinished speech."
        }
        ActionButton { Layout.alignment: Qt.AlignRight; text: "Done"; primary: true; onClicked: optionsPopup.close() }
    }
}
