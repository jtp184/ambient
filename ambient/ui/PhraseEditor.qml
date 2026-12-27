import QtQuick
import QtQuick.Controls.Basic
import QtQuick.Layouts
import "Style.js" as S

PageScroll {
    id: root
    objectName: "phraseEditor"
    required property var shell
    readonly property var prefs: shell.prefs
    readonly property var targets: {
        let choices = prefs.voiceTargets.filter(t => t !== "type")
        if (action && action !== "type" && !choices.includes(action)) choices.push(action)
        let ordered = []
        for (const group of S.voiceGroups)
            ordered.push(...choices.filter(t => S.voiceGroup(t) === group))
        return ordered
    }
    readonly property bool compact: width < 380 || shell.height < 650
    readonly property bool code: ["shell", "python"].includes(action)
    readonly property bool parameter: ["launch", "hotkey"].includes(action)
    readonly property string payload: code ? snippet.text : parameter ? value.text.trim() : ""
    property string action: "point"
    property string editing: ""
    property string removable: ""
    property bool locked: false
    property var apps: []
    property bool recording: false
    onVisibleChanged: if (!visible) recording = false
    signal saved(string key)
    Layout.fillWidth: true; Layout.fillHeight: true; Layout.preferredWidth: 444
    Layout.minimumWidth: 280; Layout.minimumHeight: 0
    function reset() {
        editing = ""; removable = ""; locked = false; recording = false
        words.clear(); response.clear(); action = "point"
        value.clear(); snippet.clear(); contentY = 0
    }
    function edit(row) {
        reset()
        editing = row.phrase; words.text = editing
        action = row.target
        removable = row.removable; locked = row.locked
        if (code) snippet.text = row.value
        if (parameter) value.text = row.value
        response.text = row.response
    }
    onActionChanged: {
        recording = false
        if (action === "launch" && !apps.length) apps = desk.installedApps()
        if (launcher) launcher.currentIndex = 0
    }

    Section {
        gap: root.compact ? 9 : 13
        inset: root.compact ? 13 : 19
        RowLayout {
            Layout.fillWidth: true
            Copy {
                Layout.fillWidth: true; strong: true; size: 17
                text: root.editing ? "Edit phrase" : "New phrase"
            }
            ActionButton {
                objectName: "newPhrase"; visible: !!root.editing
                text: root.compact ? "" : "New"; glyph: "plus"; help: "Add another phrase"; small: true; quiet: true
                onClicked: { root.reset(); words.forceActiveFocus() }
            }
            ActionButton {
                id: save; objectName: "savePhrase"
                small: true; primary: true; text: root.editing ? "Save" : "Add phrase"
                enabled: !root.recording && !!words.text.trim() && (root.action !== "reply" || !!response.text.trim())
                    && (!(root.code || root.parameter) || !!root.payload.trim())
                onClicked: {
                    const key = desk.phraseKey(words.text)
                    if (desk.phrase(words.text, root.action, response.text, root.editing, root.payload)) {
                        const creating = root.editing !== key
                        root.reset()
                        if (creating) root.saved(key)
                    }
                }
            }
        }
        ColumnLayout {
            Layout.fillWidth: true; spacing: 5
            Copy { text: "When I say"; color: S.sub; size: 13 }
            Field {
                id: words; objectName: "phraseWords"
                Accessible.name: "Words to say"
                Layout.fillWidth: true; implicitWidth: 1; maximumLength: 96
                readOnly: root.editing === "type"
                placeholderText: "e.g. Take a break"
            }
        }
        Copy {
            visible: !!root.editing && !!words.text.trim() && desk.phraseKey(words.text) !== root.editing
            Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.amber; size: 13
            text: "Saving adds these words and turns off “" + root.editing + "” in this scope."
        }
        ColumnLayout {
            Layout.fillWidth: true; spacing: 5
            Copy { text: "Action"; color: S.sub; size: 13 }
            Picker {
                id: actionPicker; objectName: "phraseAction"
                Accessible.name: "Action"
                Layout.fillWidth: true; implicitWidth: 1
                enabled: root.editing !== "type"
                model: root.targets.map(t => S.voiceAction(t, root.prefs.workspaces))
                sections: root.targets.map(S.voiceGroup)
                currentIndex: root.targets.indexOf(root.action)
                displayText: enabled ? currentText : "Type dictated text"
                onActivated: i => {
                    if (root.action !== root.targets[i]) {
                        value.clear(); snippet.clear()
                        root.action = root.targets[i]
                    }
                }
            }
        }
        Picker {
            id: launcher
            objectName: "installedApplication"
            visible: root.action === "launch" && root.apps.length > 0
            Layout.fillWidth: true; implicitWidth: 1
            Accessible.name: "Installed applications"
            model: ["Choose an installed app…", ...root.apps.map(app => app.name)]
            onActivated: i => { if (i) value.text = root.apps[i-1].value }
        }
        RowLayout {
            visible: root.parameter
            Layout.fillWidth: true; spacing: 8
            Field {
                id: value; objectName: "phraseValue"
                Layout.fillWidth: true; implicitWidth: 1
                maximumLength: 16384
                Accessible.name: root.action === "hotkey" ? "Key combination" : "Program and arguments"
                placeholderText: root.action === "hotkey" ? "e.g. Ctrl+Shift+S" : "e.g. firefox --new-window"
            }
            ActionButton {
                objectName: "recordHotkey"
                visible: root.action === "hotkey"
                small: true; selected: root.recording
                text: root.recording ? "Cancel" : "Record"
                help: "Press the keys you want to send together"
                onClicked: {
                    root.recording = !root.recording
                    if (root.recording) forceActiveFocus()
                }
                onActiveFocusChanged: if (!activeFocus) root.recording = false
                Keys.onShortcutOverride: event => { if (root.recording) event.accepted = true }
                Keys.onPressed: event => {
                    if (!root.recording) return
                    event.accepted = true
                    if (event.isAutoRepeat || [Qt.Key_Control, Qt.Key_Shift, Qt.Key_Alt, Qt.Key_Meta, Qt.Key_AltGr].includes(event.key)) return
                    if (event.key !== Qt.Key_Escape) {
                        const chord = desk.describeHotkey(event.key, event.modifiers)
                        if (chord) value.text = chord
                    }
                    root.recording = false
                }
            }
        }
        ScrollView {
            objectName: "phraseCodeView"
            visible: root.code
            Layout.fillWidth: true; Layout.preferredHeight: 124
            clip: true
            TextArea {
                id: snippet; objectName: "phraseCode"
                Accessible.name: "Code to run"
                Keys.onTabPressed: response.forceActiveFocus(Qt.TabFocusReason)
                Keys.onBacktabPressed: actionPicker.forceActiveFocus(Qt.BacktabFocusReason)
                placeholderText: root.action === "shell" ? "Shell script (/bin/sh)" : "Python 3 code"
                color: S.text; placeholderTextColor: S.dim; padding: 10
                textFormat: TextEdit.PlainText
                font.family: "Monospace"; font.pixelSize: 13
                selectionColor: S.accent; selectedTextColor: S.ink
                wrapMode: TextEdit.Wrap
                background: Rectangle { color: S.base; radius: 8; border.color: snippet.activeFocus ? S.accent : S.line }
            }
        }
        Copy {
            visible: root.parameter || root.code
            Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13
            color: root.recording ? S.accent : root.code ? S.amber : S.sub
            text: root.recording ? "Press a shortcut now. Esc cancels. Type any keys reserved by your desktop instead." :
                  (root.code ? "Only save code you trust. It runs as your user." :
                   root.action === "launch" ? "Enter a program and optional quoted arguments." : "Use + between keys. The target window must have focus.") +
                  " Requires confirmation in Control."
        }
        ColumnLayout {
            Layout.fillWidth: true; spacing: 5
            Copy { text: root.action === "reply" ? "Reply" : "Reply   ·   optional"; color: S.sub; size: 13 }
            Field {
                id: response; objectName: "phraseResponse"
                Layout.fillWidth: true; implicitWidth: 1; maximumLength: 240
                placeholderText: "e.g. Enjoy your break."
                Accessible.name: "Response"
                onAccepted: if (save.enabled) save.clicked()
            }
        }
        RowLayout {
            Layout.fillWidth: true
            ActionButton {
                visible: root.action === "reply" && root.prefs.feedback.voice !== "verbal"
                objectName: "phraseReplies"
                text: root.compact ? "Replies" : "Set up replies"; glyph: "speaker"; small: true; quiet: true
                help: "Adjust replies in Settings → Sound"
                onClicked: root.shell.settings(5)
            }
            Item { Layout.fillWidth: true }
            ActionButton {
                visible: root.locked; text: "Locked"; glyph: "lock"; small: true; quiet: true
                onClicked: root.shell.settings(2)
            }
            ActionButton {
                objectName: "removePhrase"; visible: !!root.removable
                text: root.compact ? "" : "Remove"; small: true; quiet: true; glyph: "close"; danger: true
                help: "Remove this phrase from the current scope"
                onClicked: remove.open()
            }
        }
        Prompt {
            id: remove
            heading: "Remove phrase?"
            Copy {
                Layout.fillWidth: true; wrapMode: Text.Wrap; color: S.sub
                text: "This removes “" + root.editing + "” and its saved action and reply from " +
                      (root.prefs.phraseApp || "All apps") + " in " + S.label(root.prefs.profile) + "."
            }
            RowLayout {
                Layout.fillWidth: true
                Item { Layout.fillWidth: true }
                ActionButton { text: "Keep"; small: true; onClicked: remove.close() }
                ActionButton {
                    objectName: "confirmRemovePhrase"
                    text: "Remove"; small: true; danger: true
                    onClicked: {
                        remove.close()
                        if (desk.alias("phrases", root.removable, "")) root.reset()
                    }
                }
            }
        }
    }
}
