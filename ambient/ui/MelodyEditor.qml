import QtQuick
import QtQuick.Layouts
import "Style.js" as S

Section {
    id: root
    required property var prefs
    required property string lastTune
    readonly property var options: prefs.whistle
    readonly property var commands: options.commands
    readonly property var bindings: commands.filter(c => options.patterns[c.id])
    property string commandId: "point"
    readonly property var selected: commands.find(c => c.id === commandId) || commands[0]
    readonly property string existing: options.patterns[selected.id] || ""
    property var steps: []
    readonly property string pattern: steps.join("-")
    readonly property bool valid: steps.length >= 2 && steps.some(step => step !== "same")
    readonly property var conflict: pattern && bindings.find(c => c.id !== selected.id && options.patterns[c.id] === pattern)
    readonly property string warning: valid && !conflict && bindings.length && existing !== pattern ?
        desk.whistles.warning(pattern, selected.id) : ""
    readonly property string issue: {
        if (conflict) return "Already assigned to " + conflict.name + ". Choose a different melody."
        if (!steps.length) return "Start on any note. Add 2–6 steps for the following notes."
        if (steps.length === 1) return "Add at least one more step."
        if (!valid) return "Change pitch at least once."
        if (pattern === existing) return "Already assigned to " + selected.name + "."
        if (existing) return "This replaces " + S.tune(existing) + " for " + selected.name + "."
        return (steps.length + 1) + " notes   ·   Pause after the last note."
    }
    signal closeEditor(bool saved)
    signal rehearse(string pattern)
    function load(pattern, key) {
        steps = pattern ? pattern.split("-") : []
        const existing = bindings.find(c => options.patterns[c.id] === pattern)
        commandId = key || (existing ? existing.id : "point")
    }
    inset: 15; gap: 11
    RowLayout {
        Layout.fillWidth: true
        Copy {
            Layout.fillWidth: true; size: 17; strong: true
            text: root.existing ? "Edit melody" : "New melody"
        }
        ActionButton {
            objectName: "cancelMelody"; text: "Back to whistles"; small: true; quiet: true
            onClicked: root.closeEditor(false)
        }
    }
    RowLayout {
        Layout.fillWidth: true; spacing: 8
        Repeater {
            model: ["up","down","same"]
            ActionButton {
                required property string modelData
                objectName: "step" + S.label(modelData)
                text: S.label(modelData)
                enabled: root.steps.length < 6
                small: true
                onClicked: root.steps = root.steps.concat([modelData])
            }
        }
        ActionButton {
            objectName: "undoStep"
            text: "Undo"; small: true; quiet: true; glyph: "undo"
            enabled: root.steps.length > 0
            onClicked: root.steps = root.steps.slice(0,-1)
        }
        Item { Layout.fillWidth: true }
        ActionButton {
            objectName: "useTune"
            visible: !!root.lastTune; small: true
            text: "Use last tune"
            onClicked: root.load(root.lastTune, "")
        }
    }
    Rectangle {
        Layout.fillWidth: true
        implicitHeight: preview.implicitHeight + 24
        color: S.rail; radius: 10
        RowLayout {
            id: preview
            width: parent.width - 26
            anchors.centerIn: parent
            spacing: 17
            TuneLine { pattern: root.pattern; Layout.preferredWidth: root.width < 630 ? 90 : 138; Layout.preferredHeight: 43 }
            ColumnLayout {
                Layout.fillWidth: true; spacing: 4
                Copy {
                    objectName: "melodyDraft"
                    Layout.fillWidth: true; strong: true; color: S.accent
                    text: S.tune(root.pattern) || "First note"
                    wrapMode: Text.Wrap
                }
                Copy { Layout.fillWidth: true; text: root.issue; color: root.conflict ? S.amber : S.sub; size: 13; wrapMode: Text.Wrap }
            }
            ActionButton {
                visible: root.options.player
                objectName: "playMelody"
                text: "Play"; glyph: "play"; small: true
                enabled: root.valid && root.prefs.mic === "off"
                onClicked: desk.whistles.play(root.pattern)
            }
        }
    }
    Copy {
        objectName: "melodyWarning"
        Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13
        visible: !!root.warning; text: root.warning; color: S.amber
    }
    RowLayout {
        Layout.fillWidth: true; spacing: 12
        Picker {
            id: action; objectName: "melodyCommand"
            Accessible.name: "Whistled command"
            Layout.preferredWidth: 185
            model: root.commands.map(c => c.name)
            currentIndex: root.commands.findIndex(c => c.id === root.commandId)
            onActivated: i => root.commandId = root.commands[i].id
        }
        ActionButton {
            objectName: "saveMelody"
            text: root.existing ? "Replace" : "Assign"
            primary: true
            enabled: root.valid && !root.conflict && root.pattern !== root.existing
            onClicked: if (desk.whistles.bind(root.selected.id, root.pattern)) {
                root.closeEditor(true)
            }
        }
        ActionButton {
            objectName: "rehearseTune"; text: "Practice"; small: true
            enabled: root.valid
            onClicked: root.rehearse(root.pattern)
        }
        ActionButton {
            text: "Clear"; quiet: true; small: true
            enabled: !!root.steps.length
            onClicked: root.steps = []
        }
    }
    Copy {
        objectName: "melodyUse"
        visible: root.valid
        Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13
        text: root.options.mode === "glides" ? "Melodies are off in Glides only." : root.selected.use
        color: root.options.mode === "glides" ? S.amber : S.sub
    }
}
