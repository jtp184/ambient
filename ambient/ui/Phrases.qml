import QtQuick
import QtQuick.Layouts
import "Style.js" as S

Section {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var targets: prefs.voiceTargets.filter(t => t !== "type")
    readonly property string profile: prefs.profile
    property string editing: ""
    signal reveal()
    function reset() {
        editing = ""
        words.clear()
        response.clear()
        actionPicker.currentIndex = 0
    }
    readonly property string application: prefs.phraseApp
    onProfileChanged: { reset(); search.clear() }
    onApplicationChanged: { reset(); search.clear() }
    function edit(row) {
        editing = row.phrase
        words.text = editing
        actionPicker.currentIndex = targets.indexOf(row.target)
        response.text = row.response
        reveal()
        response.forceActiveFocus()
    }
    RowLayout {
        Layout.fillWidth: true
        Copy {
            Layout.fillWidth: true; strong: true; size: 17
            text: root.editing ? "Edit phrase" : "Add a phrase"
        }
        ActionButton {
            objectName: "phraseReplies"
            text: "Spoken replies"; glyph: "speaker"; small: true; quiet: true
            help: "Adjust replies in Settings → Speech"
            onClicked: root.shell.settings(5)
        }
        ActionButton {
            objectName: "testPhrase"
            text: "Test voice"; glyph: "mic"; small: true
            onClicked: root.shell.calibrate(1)
        }
    }
    PhraseScope { prefs: root.prefs }
    RowLayout {
        Layout.fillWidth: true; spacing: 12
        Field {
            id: words; objectName: "phraseWords"
            Accessible.name: "Words to say"
            Layout.fillWidth: true; maximumLength: 96
            readOnly: root.editing === "type"
            placeholderText: "What you’ll say, e.g. Take a break"
        }
        Glyph { name: "arrow"; width: 17 }
        Picker {
            id: actionPicker; objectName: "phraseAction"
            Accessible.name: "Action"
            implicitWidth: root.width < 680 ? 202 : 240
            enabled: root.editing !== "type"
            model: root.targets.map(S.voiceAction)
            displayText: enabled ? currentText : "Type dictated text"
        }
    }
    RowLayout {
        Layout.fillWidth: true; spacing: 8
        Field {
            id: response; objectName: "phraseResponse"
            Layout.fillWidth: true; maximumLength: 240
            placeholderText: root.targets[actionPicker.currentIndex] === "reply" ? "What should Ambient say?" : "Optional reply, e.g. Enjoy your break."
            Accessible.name: "Response"
            onAccepted: if (save.enabled) save.clicked()
        }
        ActionButton {
            visible: !!root.editing
            text: "Cancel"; small: true; quiet: true
            onClicked: root.reset()
        }
        ActionButton {
            id: save; objectName: "savePhrase"
            small: true; primary: true; text: root.editing ? "Save" : "Add"
            enabled: !!words.text.trim() && (root.targets[actionPicker.currentIndex] !== "reply" || !!response.text.trim())
            onClicked: {
                const target = root.editing === "type" ? "type" : root.targets[actionPicker.currentIndex]
                if (desk.phrase(words.text, target, response.text, root.editing)) {
                    search.text = desk.phraseKey(words.text)
                    root.reset()
                }
            }
        }
    }
    Copy {
        visible: !!root.editing && !!words.text.trim() && desk.phraseKey(words.text) !== root.editing
        Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub
        text: "Saving adds the new words and turns off “" + root.editing + "” here. You can switch it back on."
    }
    ActionButton {
        id: names; objectName: "showNicknames"
        visible: !root.application
        small: true; quiet: true; tint: S.accent; checkable: true
        text: "Display and workspace nicknames"
        glyph: checked ? "down" : "right"
    }
    Nicknames { visible: names.visible && names.checked; prefs: root.prefs }
    Rectangle { Layout.fillWidth: true; height: 1; color: S.line }
    RowLayout {
        Layout.fillWidth: true
        Copy { Layout.fillWidth: true; text: root.application ? "Phrases for " + root.application : "Phrases in " + S.label(root.profile); strong: true; size: 17 }
        Field {
            id: search; objectName: "searchPhrases"
            Accessible.name: "Search phrases"
            placeholderText: "Search phrases or actions"
            Layout.preferredWidth: Math.min(root.width * 0.5, 315)
        }
        ActionButton { visible: !!search.text; small: true; glyph: "close"; help: "Clear search"; onClicked: search.clear() }
    }
    Repeater {
        id: rows
        model: root.visible ? root.prefs.phrases.filter(p => (p.phrase + " " + S.voiceAction(p.target)).toLowerCase().includes(search.text.trim().toLowerCase())) : []
        OptionRow {
            id: entry
            required property var modelData
            readonly property string key: modelData.phrase
            readonly property string removable: modelData.removable
            readonly property bool changed: !removable && modelData.changed
            readonly property bool locked: root.prefs.disabled.includes(modelData.action) ||
                (modelData.action === "close" && !root.prefs.options.allow_close) ||
                (modelData.action === "type" && !root.prefs.options.allow_typing)
            title: "“" + S.label(key) + (key === "type" ? " …" : "") + "”"
            detail: S.voiceAction(modelData.target) + (modelData.response ? "   ·   “" + modelData.response + "”" : "")
            ActionButton { visible: entry.locked; text: "Locked"; glyph: "lock"; small: true; quiet: true; onClicked: root.shell.settings(2) }
            ActionButton {
                objectName: "reset-" + entry.key
                visible: entry.changed; small: true; quiet: true; glyph: "undo"; help: "Restore inherited phrase"
                onClicked: { root.reset(); desk.resetPhrase(entry.key) }
            }
            ActionButton { visible: !!entry.removable; small: true; quiet: true; glyph: "close"; help: "Remove phrase"; onClicked: { root.reset(); desk.alias("phrases", entry.removable, "") } }
            ActionButton { objectName: "edit-" + entry.key; text: "Edit"; small: true; onClicked: root.edit(entry.modelData) }
            Toggle {
                objectName: "enable-" + entry.key
                Accessible.name: "Enable " + entry.key
                checked: entry.modelData.enabled
                onToggled: desk.enablePhrase(entry.key, checked)
            }
        }
    }
    Copy { visible: root.visible && !rows.count; text: "No phrases match your search."; color: S.sub }
}
