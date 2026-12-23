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
    readonly property bool empty: !bindings.length
    property int collection: -1
    readonly property int shown: collection < 0 ? (empty ? 1 : 0) : collection
    readonly property var chart: shown === 1 ? options.starters : shown === 2 ? options.sixNotes : options.patterns
    readonly property var rows: commands.filter(c => chart[c.id])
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
    signal reveal()
    signal rehearse(string pattern)
    function load(pattern, key) {
        steps = pattern.split("-")
        if (key) commandId = key
        reveal()
    }
    onPrefsChanged: {
        if (prefs.profile !== profile) {
            steps = []
            collection = -1
            profile = prefs.profile
        }
    }
    property string profile: ""
    heading: "Melody shortcuts"
    description: "Keep the shape and start at any pitch. Up and Down work best with a clear step. Same repeats the last note."
    gap: 14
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
                root.steps = []
                root.collection = -1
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
    Rectangle { Layout.fillWidth: true; height: 1; color: S.divider }
    RowLayout {
        Layout.fillWidth: true
        Picker {
            objectName: "melodySet"
            Accessible.name: "Browse melody shortcuts"
            model: ["Assigned (" + root.bindings.length + ")", "Short tunes", "Six notes"]
            currentIndex: root.shown
            onActivated: i => root.collection = i
        }
        Item { Layout.fillWidth: true }
        ActionButton {
            objectName: "addStarters"
            visible: root.empty && root.shown !== 0; glyph: "plus"
            text: "Assign all " + root.rows.length; small: true
            onClicked: {
                desk.whistles.starters(root.shown === 2)
                root.collection = -1
            }
        }
    }
    Copy {
        Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13; color: S.sub
        text: root.shown === 2 ? "Each tune has six notes. One missed or changed note can’t match another tune in this set. Try Melodies only if you whistle songs often." :
              root.shown === 1 ? "Start with three or four notes. Choose Try to edit or practice a tune before assigning it." :
              root.empty ? "Choose Short tunes or Six notes to explore some ideas." : "Assigned in " + S.label(root.prefs.profile)
    }
    Repeater {
        model: root.rows
        RowLayout {
            required property var modelData
            readonly property string tune: root.chart[modelData.id] || ""
            Layout.fillWidth: true; spacing: 12
            TuneLine { pattern: tune || ""; Layout.preferredWidth: 76 }
            Copy { Layout.fillWidth: true; text: S.tune(tune); strong: true; color: S.accent; wrapMode: Text.Wrap }
            Copy { Layout.preferredWidth: 125; wrapMode: Text.Wrap; color: S.sub; text: modelData.name }
            ActionButton {
                objectName: "loadMelody-" + modelData.id
                small: true; text: root.shown === 0 ? "Edit" : "Try"
                help: "Load " + modelData.name + " into the editor"
                onClicked: root.load(tune, modelData.id)
            }
            ActionButton {
                objectName: "removeMelody-" + modelData.id
                visible: root.shown === 0
                glyph: "close"; small: true; quiet: true
                help: "Remove melody for " + modelData.name
                onClicked: desk.whistles.bind(modelData.id, "")
            }
        }
    }
    Copy {
        Layout.fillWidth: true; wrapMode: Text.Wrap; size: 13
        color: root.options.mode === "glides" && !root.empty ? S.amber : S.dim
        text: (root.options.mode === "glides" && !root.empty ? "Melodies are off. Choose a mode with melodies under Live whistles. " : "") +
              "Editing turns off the mic and returns to Preview. A whistle can’t confirm, type or close a window."
    }
}
