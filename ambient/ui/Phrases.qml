import QtQuick
import QtQuick.Layouts
import "Style.js" as S

ColumnLayout {
    id: root
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property string profile: prefs.profile
    readonly property string application: prefs.phraseApp
    spacing: 12
    onProfileChanged: reset()
    onApplicationChanged: reset()
    onVisibleChanged: if (visible) desk.refreshDestinations()
    function reset() {
        if (!editor || !library) return
        editor.reset()
        library.reset()
        names.checked = false
    }
    function entry(p) {
        const locked = prefs.disabled.includes(p.action) ||
            (p.action === "close" && !prefs.options.allow_close) ||
            (p.action === "type" && !prefs.options.allow_typing)
        return Object.assign({}, p, {
            id: p.phrase, name: S.label(p.phrase) + (p.phrase === "type" ? " …" : ""),
            group: S.voiceGroup(p.target), locked: locked,
            detail: S.voiceAction(p.target, prefs.workspaces) + (p.action === "hotkey" ? "  ·  " + p.value : "") +
                    (locked ? "  ·  Locked" : p.detected ? "  ·  Detected" : p.custom ? "  ·  Custom" : "")
        })
    }
    RowLayout {
        Layout.fillWidth: true; spacing: 6
        PhraseScope {
            visible: !names.checked
            prefs: root.prefs
            Layout.minimumWidth: 1
        }
        Copy {
            visible: names.checked; Layout.fillWidth: true
            text: "Displays and workspaces"; size: 18; strong: true
        }
        ActionButton {
            id: names; objectName: "showNicknames"
            visible: !root.application
            small: true; quiet: true; checkable: true; selected: checked
            text: checked ? "Back to phrases" : "Nicknames"; glyph: checked ? "undo" : "display"
            onClicked: if (checked) desk.refreshDestinations()
        }
        ActionButton {
            objectName: "testPhrase"
            text: "Test voice"; glyph: "mic"; small: true
            onClicked: root.shell.tryVoice(editor.editing ||
                (library.matches.length === 1 ? library.matches[0].phrase : ""))
        }
    }
    PageScroll {
        visible: names.checked
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0
        Nicknames { prefs: root.prefs }
    }
    RowLayout {
        visible: !names.checked
        Layout.fillWidth: true; Layout.fillHeight: true; Layout.minimumHeight: 0
        spacing: root.width < 680 ? 10 : 16
        CommandLibrary {
            id: library
            entries: root.visible ? root.prefs.phrases.map(p => root.entry(p)) : []
            groups: S.voiceGroups
            selected: editor.editing
            onChoose: entry => editor.edit(entry)
            onToggleEntry: (key, on) => desk.enablePhrase(key, on)
            onToggleMatches: (keys, on) => desk.enablePhrases(keys, on)
            onRestore: key => { if (editor.editing === key) editor.reset(); desk.resetPhrase(key) }
        }
        PhraseEditor {
            id: editor
            shell: root.shell
            onSaved: key => library.reset(key)
        }
    }
}
